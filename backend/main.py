from datetime import datetime, timezone, timedelta
from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine, URL, ForeignKey, select, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session, sessionmaker
from pwdlib import PasswordHash
import jwt
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

class Settings(BaseSettings):
    DB_HOST: str='localhost'
    DB_PORT: int=5432
    DB_NAME: str='resolvehub'
    DB_USER: str='resolvehub_user'
    DB_PASSWORD: str
    JWT_SECRET: str=Field(min_length=32)
    model_config=SettingsConfigDict(env_file=Path(__file__).with_name('.env'),extra='ignore')

class Base(DeclarativeBase): pass
class User(Base):
    __tablename__='users'
    id: Mapped[int]=mapped_column(primary_key=True)
    email: Mapped[str]=mapped_column(unique=True)
    password: Mapped[str]
    role: Mapped[str]
    skill: Mapped[str]=mapped_column(default='')
class Incident(Base):
    __tablename__='incidents'
    id: Mapped[int]=mapped_column(primary_key=True)
    title: Mapped[str]
    status: Mapped[str]=mapped_column(default='Open')
class Ticket(Base):
    __tablename__='tickets'
    id: Mapped[int]=mapped_column(primary_key=True)
    title: Mapped[str]
    description: Mapped[str]
    category: Mapped[str]
    priority: Mapped[str]
    status: Mapped[str]=mapped_column(default='Open')
    creator: Mapped[int]=mapped_column(ForeignKey('users.id'))
    assignee: Mapped[int|None]=mapped_column(ForeignKey('users.id'),index=True)
    incident_id: Mapped[int|None]=mapped_column(ForeignKey('incidents.id'))
    created: Mapped[datetime]
    due: Mapped[datetime]
    resolved: Mapped[datetime|None]
class Audit(Base):
    __tablename__='audit_logs'
    id: Mapped[int]=mapped_column(primary_key=True)
    actor: Mapped[int]=mapped_column(ForeignKey('users.id'))
    action: Mapped[str]
    ticket_id: Mapped[int]=mapped_column(ForeignKey('tickets.id'))
    created: Mapped[datetime]

def now(): return datetime.now(timezone.utc).replace(tzinfo=None)
HOURS={'Critical':2,'High':8,'Medium':24,'Low':72}
CATEGORIES=['Network','Hardware','Software','Access','Email']
def sla(t, at=None):
    at=t.resolved or at or now()
    if t.resolved: return 'Met' if at<=t.due else 'Breached'
    if at>=t.due: return 'Breached'
    return 'At risk' if (at-t.created)>=(t.due-t.created)*.75 else 'On track'

def matches(query, candidates, threshold=0.55, limit=5):
    if not candidates:
        return []

    try:
        vectors = TfidfVectorizer(
            stop_words='english',
            ngram_range=(1, 2)
        ).fit_transform(
            [query] + [description for _, description in candidates]
        )

    except ValueError:
        return []

    scores = cosine_similarity(
        vectors[0:1],
        vectors[1:]
    ).ravel()

    results = [
        {
            'ticket_id': ticket_id,
            'score': round(float(score), 3)
        }
        for (ticket_id, _), score in zip(candidates, scores)
        if score >= threshold
    ]

    results.sort(
        key=lambda item: (-item['score'], item['ticket_id'])
    )

    return results if limit is None else results[:limit]


def make_app():
    settings=Settings()
    engine=create_engine(URL.create('postgresql+psycopg',username=settings.DB_USER,password=settings.DB_PASSWORD,host=settings.DB_HOST,port=settings.DB_PORT,database=settings.DB_NAME),pool_pre_ping=True)
    factory=sessionmaker(engine,expire_on_commit=False)
    app=FastAPI(title='ResolveHub')
    app.add_middleware(CORSMiddleware,allow_origins=['http://localhost:5173','http://127.0.0.1:5173'],allow_methods=['*'],allow_headers=['*'])
    def db():
        with factory() as s: yield s
    bearer=HTTPBearer()
    hasher=PasswordHash.recommended()
    def user(c:HTTPAuthorizationCredentials=Depends(bearer),s:Session=Depends(db)):
        try: u=s.get(User,int(jwt.decode(c.credentials,settings.JWT_SECRET,algorithms=['HS256'])['sub']))
        except (jwt.PyJWTError,ValueError,KeyError): u=None
        if not u: raise HTTPException(401,'Invalid token')
        return u
    def admin(u):
        if u.role!='admin': raise HTTPException(403,'Admin required')
    def visible(s,u):
        q=select(Ticket)
        if u.role=='employee': q=q.where(Ticket.creator==u.id)
        if u.role=='technician': q=q.where(Ticket.assignee==u.id)
        return q
    def ticket(s,u,i):
        t=s.scalar(visible(s,u).where(Ticket.id==i))
        if not t: raise HTTPException(404,'Ticket not found')
        return t
    def output(t): return {k:getattr(t,k) for k in ['id','title','description','category','priority','status','creator','assignee','incident_id','created','due','resolved']}|{'sla':sla(t)}
    def audit(s,u,t,action): s.add(Audit(actor=u.id,ticket_id=t.id,action=action,created=now()))
    class Login(BaseModel):
        email:str
        password:str
    class NewTicket(BaseModel):
        title:str=Field(min_length=3,max_length=200)
        description:str=Field(min_length=5,max_length=5000)
        category:str
        priority:str
    class Status(BaseModel): status:str
    class Group(BaseModel): ticket_ids:list[int]=Field(min_length=2); title:str=Field(min_length=3,max_length=200)
    class Assign(BaseModel): user_id:int
    @app.get('/health')
    def health(s:Session=Depends(db)):
        s.execute(text('SELECT 1')); return {'status':'healthy'}
    @app.post('/login')
    def login(p:Login,s:Session=Depends(db)):
        u=s.scalar(select(User).where(User.email==p.email))
        if not u or not hasher.verify(p.password,u.password): raise HTTPException(401,'Invalid credentials')
        return {'token':jwt.encode({'sub':str(u.id),'exp':datetime.now(timezone.utc)+timedelta(hours=4)},settings.JWT_SECRET,algorithm='HS256'),'role':u.role}
    @app.get('/tickets')
    def listing(s:Session=Depends(db),u:User=Depends(user)): return [output(t) for t in s.scalars(visible(s,u).order_by(Ticket.id.desc()))]
    @app.post('/tickets',status_code=201)
    def create(p:NewTicket,s:Session=Depends(db),u:User=Depends(user)):
        if p.category not in CATEGORIES or p.priority not in HOURS: raise HTTPException(422,'Invalid category or priority')
        # Serialize assignment decisions to avoid concurrent workload races.
        s.execute(text('SELECT pg_advisory_xact_lock(82001)'))
        techs=list(s.scalars(select(User).where(User.role=='technician',User.skill==p.category)))
        def load(v): return s.scalar(select(func.count()).select_from(Ticket).where(Ticket.assignee==v.id,Ticket.status.in_(['Open','In Progress'])))
        chosen=min(techs,key=lambda v:(load(v),v.id),default=None)
        at=now(); t=Ticket(**p.model_dump(),creator=u.id,assignee=chosen.id if chosen else None,created=at,due=at+timedelta(hours=HOURS[p.priority]))
        s.add(t);s.flush();audit(s,u,t,'Created');s.commit();return output(t)
    @app.patch('/tickets/{i}/status')
    def status(i:int,p:Status,s:Session=Depends(db),u:User=Depends(user)):
        if u.role=='employee': raise HTTPException(403,'Staff required')
        t=ticket(s,u,i)
        transitions={'Open':['In Progress'],'In Progress':['Resolved'],'Resolved':['Closed','In Progress'],'Closed':[]}
        if p.status not in transitions[t.status]: raise HTTPException(409,'Invalid transition')
        if t.incident_id: raise HTTPException(409,'Grouped tickets are managed through the incident')
        t.status=p.status
        if p.status=='Resolved': t.resolved=now()
        if p.status=='In Progress': t.resolved=None
        audit(s,u,t,'Status: '+p.status);s.commit();return output(t)
    @app.get('/technicians')
    def technicians(s:Session=Depends(db),u:User=Depends(user)):
        admin(u);return [{'id':v.id,'email':v.email,'skill':v.skill} for v in s.scalars(select(User).where(User.role=='technician'))]
    @app.post('/tickets/{i}/assign')
    def assign(i:int,p:Assign,s:Session=Depends(db),u:User=Depends(user)):
        admin(u);s.execute(text('SELECT pg_advisory_xact_lock(82001)'));t=ticket(s,u,i);v=s.get(User,p.user_id)
        if not v or v.role!='technician': raise HTTPException(422,'Invalid technician')
        t.assignee=v.id;audit(s,u,t,'Manual assignment');s.commit();return output(t)

    @app.get('/tickets/{i}/duplicates')
    def duplicates(
        i: int,
        s: Session = Depends(db),
        u: User = Depends(user)
    ):
        if u.role == 'employee':
            raise HTTPException(403, 'Staff required')

        t = ticket(s, u, i)

        if t.status not in ['Open', 'In Progress']:
            return []

        if t.incident_id is not None:
            return []

        others = s.scalars(
            visible(s, u).where(
                Ticket.id != i,
                Ticket.category == t.category,
                Ticket.status.in_(['Open', 'In Progress']),
                Ticket.incident_id.is_(None),
                Ticket.created >= now() - timedelta(days=30)
            )
        )

        candidates = [
            (v.id, v.title + ' ' + v.description)
            for v in others
        ]

        return matches(
            t.title + ' ' + t.description,
            candidates,
            threshold=0.55,
            limit=5
        )



    @app.get('/tickets/{i}/recommendations')
    def recommendations(
        i: int,
        s: Session = Depends(db),
        u: User = Depends(user)
    ):
        admin(u)
        t = ticket(s, u, i)

        result = {
            'active_duplicates': [],
            'active_incidents': [],
            'historical_incidents': [],
            'possible_recurring_issue': False
        }

        if t.status not in ['Open', 'In Progress']:
            return result

        if t.incident_id is not None:
            return result

        others = list(s.scalars(
            select(Ticket).where(
                Ticket.id != i,
                Ticket.category == t.category
            )
        ))

        active_tickets = []
        active_incident_tickets = []
        historical_tickets = []
        incident_map = {}

        for v in others:
            if v.incident_id is None:
                if (
                    v.status in ['Open', 'In Progress']
                    and v.created >= now() - timedelta(days=30)
                ):
                    active_tickets.append(v)
                continue

            inc = s.get(Incident, v.incident_id)

            if inc is None:
                continue

            incident_map[inc.id] = inc

            if (
                inc.status == 'Open'
                and v.status in ['Open', 'In Progress']
            ):
                active_incident_tickets.append(v)

            elif (
                inc.status == 'Resolved'
                and v.status in ['Resolved', 'Closed']
            ):
                historical_tickets.append(v)

        query = t.title + ' ' + t.description

        def compare(items, threshold, limit=None):
            return matches(
                query,
                [
                    (v.id, v.title + ' ' + v.description)
                    for v in items
                ],
                threshold=threshold,
                limit=limit
            )

        result['active_duplicates'] = compare(
            active_tickets,
            threshold=0.55,
            limit=5
        )

        def incident_results(items, threshold):
            scores = compare(items, threshold)
            lookup = {v.id: v for v in items}
            grouped = {}

            for match in scores:
                v = lookup[match['ticket_id']]
                inc = incident_map[v.incident_id]

                if inc.id not in grouped:
                    grouped[inc.id] = {
                        'incident_id': inc.id,
                        'title': inc.title,
                        'status': inc.status,
                        'score': match['score'],
                        'matched_ticket_ids': []
                    }

                entry = grouped[inc.id]

                entry['score'] = max(
                    entry['score'],
                    match['score']
                )

                entry['matched_ticket_ids'].append(v.id)

            return sorted(
                grouped.values(),
                key=lambda item: (
                    -item['score'],
                    item['incident_id']
                )
            )[:5]

        result['active_incidents'] = incident_results(
            active_incident_tickets,
            threshold=0.55
        )

        result['historical_incidents'] = incident_results(
            historical_tickets,
            threshold=0.40
        )

        result['possible_recurring_issue'] = bool(
            result['historical_incidents']
        )

        return result


    @app.post('/incidents', status_code=201)
    def group(
        p: Group,
        s: Session = Depends(db),
        u: User = Depends(user)
    ):
        admin(u)

        ids = sorted(set(p.ticket_ids))

        ts = list(s.scalars(
            select(Ticket)
            .where(Ticket.id.in_(ids))
            .order_by(Ticket.id)
            .with_for_update()
        ))

        if (
            len(ids) < 2
            or len(ts) != len(ids)
            or any(
                t.incident_id
                or t.status not in ['Open', 'In Progress']
                for t in ts
            )
        ):
            raise HTTPException(
                409,
                'Select at least two ungrouped active tickets'
            )

        categories = {t.category for t in ts}

        if len(categories) != 1:
            raise HTTPException(
                409,
                'All tickets must belong to the same category'
            )

        inc = Incident(title=p.title)
        s.add(inc)
        s.flush()

        for t in ts:
            t.incident_id = inc.id
            audit(s, u, t, 'Grouped into incident')

        s.commit()

        return {'id': inc.id}


    @app.get('/incidents')
    def incidents(s:Session=Depends(db),u:User=Depends(user)):
        admin(u);return [{'id':v.id,'title':v.title,'status':v.status,'tickets':s.scalar(select(func.count()).select_from(Ticket).where(Ticket.incident_id==v.id))} for v in s.scalars(select(Incident))]

    @app.post('/incidents/{i}/tickets')
    def join_incident(
        i: int,
        ticket_id: int,
        s: Session = Depends(db),
        u: User = Depends(user)
    ):
        admin(u)

        inc = s.scalar(
            select(Incident)
            .where(Incident.id == i)
            .with_for_update()
        )

        if inc is None:
            raise HTTPException(404, 'Incident not found')

        if inc.status != 'Open':
            raise HTTPException(
                409,
                'Cannot join a resolved incident'
            )

        t = s.scalar(
            select(Ticket)
            .where(Ticket.id == ticket_id)
            .with_for_update()
        )

        if t is None:
            raise HTTPException(404, 'Ticket not found')

        if t.status not in ['Open', 'In Progress']:
            raise HTTPException(
                409,
                'Only active tickets can join incidents'
            )

        if t.incident_id is not None:
            raise HTTPException(
                409,
                'Ticket already belongs to an incident'
            )

        categories = set(s.scalars(
            select(Ticket.category).where(
                Ticket.incident_id == i
            )
        ))

        if categories != {t.category}:
            raise HTTPException(
                409,
                'Ticket category does not match incident'
            )

        t.incident_id = inc.id

        audit(
            s, u, t,
            f'Joined existing incident #{inc.id}'
        )

        s.commit()

        return {
            'message': 'Ticket successfully added to incident',
            'incident_id': inc.id,
            'ticket_id': t.id
        }

    @app.post('/incidents/{i}/resolve')
    def resolve(i:int,s:Session=Depends(db),u:User=Depends(user)):
        admin(u);inc=s.scalar(select(Incident).where(Incident.id==i).with_for_update())
        if not inc or inc.status!='Open': raise HTTPException(409,'Incident unavailable')
        inc.status='Resolved'
        for t in s.scalars(select(Ticket).where(Ticket.incident_id==i).with_for_update()): t.status='Resolved';t.resolved=now();audit(s,u,t,'Incident resolved')
        s.commit();return {'status':'Resolved'}
    @app.get('/dashboard')
    def dashboard(s:Session=Depends(db),u:User=Depends(user)):
        ts=list(s.scalars(visible(s,u)));return {'total':len(ts),'active':sum(t.status in ['Open','In Progress'] for t in ts),'resolved':sum(t.status in ['Resolved','Closed'] for t in ts),'at_risk':sum(sla(t)=='At risk' for t in ts),'breached':sum(sla(t)=='Breached' for t in ts)}
    app.state.engine=engine;app.state.factory=factory
    return app
