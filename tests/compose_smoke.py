"""Run against a freshly created disposable Compose project with default config."""
from test_integration import call

orders='http://127.0.0.1:8000'
inventory='http://127.0.0.1:8001'
payload={'sku':'COFFEE','quantity':2}
assert call(orders,'/health')[0]==200
assert call(inventory,'/health')[0]==200
before=call(inventory,'/stock/COFFEE')[1]['available']
assert before==100, 'Use fresh disposable volumes'
for _ in range(2):
    status,body,_=call(orders,'/orders/compose-smoke',payload)
    assert status==200 and body['status']=='CONFIRMED'
assert call(inventory,'/stock/COFFEE')[1]['available']==98
print('Compose smoke: independent services and duplicate-safe reservation PASS')
