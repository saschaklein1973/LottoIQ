import json, pathlib, datetime as dt, secrets, urllib.request
from zoneinfo import ZoneInfo
p=pathlib.Path('lotto-history.json'); now=dt.datetime.now(ZoneInfo('Europe/Berlin')); today=now.date()
s=json.loads(p.read_text()) if p.exists() else {'start':today.isoformat(),'tickets':[],'results':{},'missed':[]}
rng=secrets.SystemRandom()
# Only prepare future dates, never reconstruct past predictions.
for i in range(1,8):
 d=today+dt.timedelta(days=i)
 if d.weekday() not in (2,5): continue
 target=d.isoformat()
 if any(t['target']==target for t in s['tickets']): continue
 for kind,slots,n in [('normal',range(1,7),6),('system',[1],12)]:
  for slot in slots:
   s['tickets'].append(dict(target=target,kind=kind,slot=slot,nums=sorted(rng.sample(range(1,50),n)),strategy='random',spec='12/22' if kind=='system' else None,created=today.isoformat(),createdAt=now.isoformat(),superzahl=rng.randrange(10)))
try:
 with urllib.request.urlopen('https://raw.githubusercontent.com/enoks/LottOrakel-Data/main/draws.json',timeout=30) as r: data=json.load(r)
 for x in data:
  date=x['date']; nums=x['numbers']
  if s['start']<=date<=today.isoformat() and len(nums)==6 and len(set(nums))==6 and all(type(n)==int and 1<=n<=49 for n in nums):
   result=s['results'].setdefault(date,{})
   if 'nums' in result and sorted(result['nums'])!=sorted(nums):
    print('Abweichende Ziehung, nicht überschrieben:',date); continue
   result.update(date=date,nums=nums)
   sz=x.get('superzahl')
   if type(sz)==int and 0<=sz<=9: result['superzahl']=sz
 s['feedError']=False
except Exception as e:
 print('Archiv:',e); s['feedError']=True
# Official latest published payout rates; keep older rates intact.
from decimal import Decimal, InvalidOperation

def import_quoten(payload, state, today):
 date=dt.datetime.strptime(payload['Datum'], '%d.%m.%Y').date().isoformat()
 if not state['start']<=date<=today.isoformat() or date not in state['results']:
  raise ValueError('Kein passendes Ziehungsergebnis: '+date)
 rates={}
 for i in range(1,10):
  value=payload.get('Gewinnklasse'+str(i))
  if type(value) not in (int,float,Decimal,str): continue
  try:
   amount=Decimal(str(value).strip())
  except InvalidOperation:
   continue
  if amount.is_finite() and amount>0 and amount==amount.quantize(Decimal('0.01')):
   rates[str(i)]=float(amount)
 if not rates: raise ValueError('Keine gueltigen Gewinnquoten')
 result=state['results'][date]
 result.setdefault('quoten',{}).update(rates)
 result['quotenQuelle']='LOTTO Hessen'
 return date,len(rates)

try:
 req=urllib.request.Request('https://services.lotto-hessen.de/spielinformationen/quoten/lotto',headers={'Accept':'application/json'})
 with urllib.request.urlopen(req,timeout=30) as r: payload=json.load(r,parse_float=Decimal)
 print('QUOTEN-DIAGNOSE:', json.dumps(payload, ensure_ascii=False, default=str)[:20000])
 date,count=import_quoten(payload,s,today)
 print('Gewinnquoten:',date,count)
 s['quotenError']=False
except Exception as e:
 print('Gewinnquoten:',e); s['quotenError']=True
s['missed']=sorted(d for d in s['results'] if not any(t['target']==d for t in s['tickets']))
s['updated']=now.isoformat(); p.write_text(json.dumps(s,ensure_ascii=False,separators=(',',':'))+'\n')
