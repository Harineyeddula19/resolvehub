from getpass import getpass
from main import make_app, Base, User, CATEGORIES, PasswordHash, select
app=make_app(); Base.metadata.create_all(app.state.engine)
password=getpass('Choose demo account password (minimum 12 characters): ')
if len(password)<12: raise SystemExit('Password too short')
h=PasswordHash.recommended().hash(password)
with app.state.factory() as s:
    for email,role,skill in [('admin@demo.local','admin',''),('employee@demo.local','employee','')]+[(f'{c.lower()}@demo.local','technician',c) for c in CATEGORIES]:
        if not s.scalar(select(User).where(User.email==email)): s.add(User(email=email,role=role,skill=skill,password=h))
    s.commit()
print('Demo accounts ready; existing accounts unchanged.')
