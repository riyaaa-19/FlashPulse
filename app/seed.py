import random, sys
from sqlalchemy import text
from main import engine

DDL = [
    'CREATE TABLE IF NOT EXISTS deals (id INT PRIMARY KEY, title VARCHAR(100), '
    'price_cents INT, discount_pct INT, stock INT)',
    'CREATE TABLE IF NOT EXISTS claims (id BIGINT AUTO_INCREMENT PRIMARY KEY, deal_id INT, '
    'user_id VARCHAR(40), created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, INDEX idx_deal (deal_id))',
]

# "python seed.py index" adds an index on discount_pct (used in a later experiment)
if len(sys.argv) > 1 and sys.argv[1] == 'index':
    with engine.begin() as c:
        c.execute(text('CREATE INDEX idx_discount ON deals (discount_pct)'))
    print('index created')
else:
    with engine.begin() as c:
        for q in DDL:
            c.execute(text(q))
        c.execute(text('DELETE FROM claims'))
        c.execute(text('DELETE FROM deals'))
        # deal 2 has stock 100 (oversell test); deals 1 and 3 to 10 never sell out
        for start in range(1, 50001, 1000):
            rows = [{'id': i, 't': f'Deal {i}', 'p': random.randint(500, 50000),
                     'd': random.randint(5, 90),
                     's': 100 if i == 2 else 100000 if i <= 10 else random.randint(10, 500)}
                    for i in range(start, start + 1000)]
            c.execute(text('INSERT INTO deals VALUES (:id, :t, :p, :d, :s)'), rows)
    print('seeded')
