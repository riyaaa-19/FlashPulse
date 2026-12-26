import json, os, random, time
import boto3, redis
from fastapi import FastAPI, Header, HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

def db_url():
    if os.environ.get('DB_URL'):  # used for local development
        return os.environ['DB_URL']
    sm = boto3.client('secretsmanager', region_name=os.environ['AWS_REGION'])
    s = json.loads(sm.get_secret_value(SecretId=os.environ['DB_SECRET_ARN'])['SecretString'])
    return URL.create('mysql+pymysql', username=s['username'], password=s['password'],
                      host=os.environ['DB_HOST'], database='flashpulse')

engine = create_engine(db_url(), pool_size=10, max_overflow=5, pool_pre_ping=True)
r = redis.Redis(host=os.environ['REDIS_HOST'], port=6379, decode_responses=True,
                socket_timeout=0.3, socket_connect_timeout=0.3)
cfg = {'mode': os.environ.get('CACHE_MODE', 'off'), 'ttl': int(os.environ.get('TTL', '60'))}
stats = {'hits': 0, 'misses': 0, 'db_reads': 0}
app = FastAPI()

def load_deal(deal_id):
    stats['db_reads'] += 1
    sql = ('SELECT id, title, price_cents, discount_pct, stock, '
           '(SELECT COUNT(*) FROM claims WHERE deal_id = :i) AS claims '
           'FROM deals WHERE id = :i')
    with engine.connect() as c:
        row = c.execute(text(sql), {'i': deal_id}).mappings().first()
    return dict(row) if row else None

def load_top():
    stats['db_reads'] += 1
    sql = ('SELECT id, title, price_cents, discount_pct, stock FROM deals '
           'WHERE stock > 0 ORDER BY discount_pct DESC, id LIMIT 20')
    with engine.connect() as c:
        return [dict(x) for x in c.execute(text(sql)).mappings().all()]

def cached(key, loader):
    mode = cfg['mode']
    if mode == 'off':
        return loader()
    try:
        raw = r.get(key)
        if raw is not None:
            stats['hits'] += 1
            return json.loads(raw)
        stats['misses'] += 1
        if mode == 'lock' and not r.set('lock:' + key, 1, nx=True, ex=5):
            for _ in range(20):  # another request is refilling the key: wait up to 1 second
                time.sleep(0.05)
                raw = r.get(key)
                if raw is not None:
                    return json.loads(raw)
        value = loader()
        ttl = cfg['ttl'] + (random.randint(0, 15) if mode in ('jitter', 'lock') else 0)
        r.set(key, json.dumps(value), ex=ttl)
        return value
    except redis.RedisError:
        return loader()  # the cache is down: the database still answers

@app.get('/health')
def health():
    return {'ok': True, **cfg}

@app.get('/deals')
def top_deals():
    return cached('deals:top', load_top)

@app.get('/deals/{deal_id}')
def get_deal(deal_id: int):
    d = cached(f'deal:{deal_id}', lambda: load_deal(deal_id))
    if d is None:
        raise HTTPException(404, 'not found')
    return d

@app.post('/deals/{deal_id}/claim')
def claim(deal_id: int, user: str = 'anon'):
    with engine.begin() as c:  # one transaction
        res = c.execute(text('UPDATE deals SET stock = stock - 1 WHERE id = :i AND stock > 0'),
                        {'i': deal_id})
        if res.rowcount == 0:
            raise HTTPException(409, 'sold out or not found')
        c.execute(text('INSERT INTO claims (deal_id, user_id) VALUES (:i, :u)'),
                  {'i': deal_id, 'u': user})
    if cfg['mode'] != 'off':  # only after the commit
        try:
            r.delete(f'deal:{deal_id}')
        except redis.RedisError:
            pass
    return {'claimed': True}

def check(token):
    if token != os.environ['ADMIN_TOKEN']:
        raise HTTPException(403, 'bad token')

@app.post('/admin/config')
def set_config(mode: str, ttl: int = 60, x_admin_token: str = Header(...)):
    check(x_admin_token)
    if mode not in ('off', 'basic', 'jitter', 'lock'):
        raise HTTPException(400, 'mode must be off, basic, jitter or lock')
    cfg['mode'], cfg['ttl'] = mode, ttl
    return cfg

@app.post('/admin/reset')
def reset(x_admin_token: str = Header(...)):
    check(x_admin_token)
    r.flushdb()
    for k in stats:
        stats[k] = 0
    return {'reset': True}

@app.get('/stats')
def get_stats():
    return {**stats, **cfg}
