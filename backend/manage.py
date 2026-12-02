"""Initialize an empty development database or seed synthetic demo accounts."""
import sys,json,os
from pathlib import Path
from dotenv import load_dotenv
from argon2 import PasswordHasher
HERE=Path(__file__).resolve().parent
load_dotenv(HERE/'.env')
from database import get_connection
import account_service,checkpoint_db
if len(sys.argv)!=2 or sys.argv[1] not in ('setup','seed'):
    raise SystemExit('Usage: python manage.py setup|seed')
if sys.argv[1]=='setup':
    with get_connection() as conn,conn.cursor() as cur: cur.execute((HERE/'schema.sql').read_text())
    account_service.setup(); checkpoint_db.setup_checkpoints()
else:
    if os.getenv('ALLOW_DEMO_SEED')!='true': raise SystemExit('Set ALLOW_DEMO_SEED=true in a disposable local database only.')
    ph=PasswordHasher()
    with get_connection() as conn,conn.cursor() as cur:
        for email,role in [('customer1@example.test','customer'),('staff@example.test','emp')]:
            cur.execute('INSERT INTO users(email,password_hash,email_verified,role) VALUES (%s,%s,TRUE,%s) ON CONFLICT(email) DO NOTHING',(email,ph.hash('Demo-Only-Riverside-2026!'),role))
        for o in json.loads((HERE.parent/'evaluation'/'orders.json').read_text()):
            cur.execute('INSERT INTO orders(order_id,customer_name,customer_email,item,amount_rm,status,ordered_days_ago,delivered_days_ago,tracking) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(order_id) DO NOTHING',tuple(o[k] for k in ('order_id','customer_name','customer_email','item','amount_rm','status','ordered_days_ago','delivered_days_ago','tracking')))
    print('Demo accounts seeded; existing rows unchanged.')
