# Etapa 5: gestão de entregas. Uso: python3 tests/t_etapa5.py <pasta do app>
import json, sys, subprocess, time, datetime, urllib.parse as up
from playwright.sync_api import sync_playwright
ROOT=sys.argv[1] if len(sys.argv)>1 else '.'; PORT=8126
srv=subprocess.Popen(['python3','-m','http.server',str(PORT),'-d',ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
errs=[]; res=[]
def ok(c,m): res.append(('OK ' if c else 'FALHOU ')+m)
LS="JSON.parse(localStorage.getItem('lanchonete_v1'))"
d=datetime.date.today(); hoje=d.isoformat(); ontem=(d-datetime.timedelta(days=1)).isoformat(); ante=(d-datetime.timedelta(days=2)).isoformat()
def O(id,num,dia,status,tipo='delivery',**k):
 o={'id':id,'ts':1765000000000+num,'num':num,'dia':dia,'hora':'19:%02d'%num,'status':status,'tipo':tipo,'ref':'Cliente '+id,'end':'Rua '+id+', 1 · Tel: (41) 99999-00%02d'%num,'itens':[{'nome':'X','preco':30,'qtd':1,'obs':''}],'sub':30,'taxa':5,'total':35,'pag':'A pagar','rec':0,'pago':0,'troco':0,'obs':''}
 o.update(k); return o
SEED={'menu':[{'id':'m1','nome':'Bacon Burguer','preco':22,'cat':'Lanches'}],'comandas':[],'estoque':[],'icons':{},
 'config':{'titulo':'Atendimento Black Rock','corTopo':'preto'},'seq':{'d':hoje,'n':9},'seqC':{'d':'','n':0},'clientes':[],
 'orders':[O('a',1,hoje,'novo',cli={'nome':'Cliente a','tel':'41999990001','endTxt':'Rua a, 1','end':None,'lat':-24.97,'lng':-49.08}),
  O('b',2,hoje,'entregue',pag='Pix',pago=35),            # antigo, já entregue
  O('c',3,hoje,'pronto'),
  O('d',4,hoje,'novo',tipo='balcao'),                     # não é delivery
  O('e',5,hoje,'cancelado'),                              # cancelado
  O('f',6,ontem,'preparo'),                               # pendente de ontem
  O('g',7,ante,'novo')]}                                  # antigo demais
try:
 with sync_playwright() as p:
  b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
  ctx=b.new_context(viewport={'width':390,'height':844},device_scale_factor=2)
  ctx.add_init_script("window.__urls=[];window.open=(u)=>{window.__urls.push(u);return {}}")
  pg=ctx.new_page(); pg.on('pageerror',lambda e:errs.append(str(e)))
  pg.route('**/cdnjs.cloudflare.com/**',lambda r:r.abort()); pg.route('**/tile.openstreetmap.org/**',lambda r:r.abort())
  pg.goto(f'http://localhost:{PORT}/index.html')
  pg.evaluate("s=>localStorage.setItem('lanchonete_v1',JSON.stringify(s))",SEED); pg.reload(); pg.wait_for_timeout(700)
  antes={o['id']:o for o in pg.evaluate(LS)['orders']}
  ok(pg.is_visible('.tile.t-del') and pg.inner_text('#tbDel')=='3','tile Delivery com 3 entregas pendentes (a, c, f)')
  pg.screenshot(path='/home/claude/tests/e5_01_home.png')
  pg.click('.tile.t-del'); pg.wait_for_timeout(200)
  ids=lambda: pg.eval_on_selector_all('#dlLista [data-oid]','l=>l.map(x=>x.dataset.oid)')
  ok(ids()==['a','c','f'],'Aguardando: a, c e f de ontem; sem balcão, cancelado e antigos '+str(ids()))
  tx=pg.inner_text('#dlLista').replace('\xa0',' ')
  ok('(41) 99999-0001' in tx and '(41) 99999-0003' in tx and 'R$ 5,00' in tx and '19:01' in tx,'mostra telefone (também de pedido antigo), taxa e horário')
  pg.screenshot(path='/home/claude/tests/e5_02_aguardando.png')
  pg.click('[data-dla=entregue]'); pg.wait_for_timeout(100)
  ok(ids()==['b'],'Entregues: pedido antigo já entregue')
  pg.click('[data-dla=aguardando]')
  # saiu
  pg.click('#dlLista [data-dst=saiu][data-id=a]'); pg.wait_for_timeout(150)
  o=[x for x in pg.evaluate(LS)['orders'] if x['id']=='a'][0]
  ok(o['ent']['st']=='saiu' and o['ent']['saiu']>0,'Saiu para entrega grava o.ent')
  ok(pg.inner_text('#tbDel')=='3' and ids()==['c','f'],'some de Aguardando, contador continua 3')
  pg.click('[data-dla=saiu]'); pg.wait_for_timeout(100)
  ok(ids()==['a'] and 'saiu ' in pg.inner_text('#dlLista'),'aparece em Saiu com o horário')
  pg.screenshot(path='/home/claude/tests/e5_03_saiu.png')
  # entregue
  pg.click('#dlLista [data-dst=entregue][data-id=a]'); pg.wait_for_timeout(200)
  modais=pg.eval_on_selector_all('.modal:not(.hide)','l=>l.map(x=>x.id)')
  ok(modais==[],'marcar entregue não abre recebimento nem outra tela')
  o=[x for x in pg.evaluate(LS)['orders'] if x['id']=='a'][0]
  ok(o['ent']['st']=='entregue' and o['ent']['entregue']>=o['ent']['saiu'],'Entregue grava horário')
  sem=lambda x:{k:v for k,v in x.items() if k!='ent'}
  depois={o['id']:o for o in pg.evaluate(LS)['orders']}
  ok(all(sem(depois[k])==antes[k] for k in antes),'status do pedido, valores e pagamento idênticos aos de antes')
  ok(pg.inner_text('#tbDel')=='2','contador cai para 2')
  pg.click('[data-dla=entregue]'); pg.wait_for_timeout(100)
  ok(ids()==['a','b'],'Entregues: mais recente primeiro')
  pg.click('#dlLista [data-dst=saiu][data-id=a]'); pg.wait_for_timeout(100)
  o=[x for x in pg.evaluate(LS)['orders'] if x['id']=='a'][0]
  ok(o['ent']['st']=='saiu' and 'entregue' not in o['ent'],'Desfazer entrega volta para Saiu')
  # rota e localização
  pg.click('[data-dla=saiu]'); pg.click('#dlLista [data-drota=a]'); u=pg.evaluate('window.__urls.pop()')
  ok(up.parse_qs(up.urlparse(u).query)['destination']==['-24.97,-49.08'],'Rota usa coordenadas')
  pg.click('#dlLista [data-dloc=a]'); pg.wait_for_timeout(800)
  ok(pg.is_visible('#mapaModal') and pg.locator('#mapaBox .mPin').count()==1,'Localização abre o ponto no mapa interno')
  pg.click('#mapaX')
  pg.click('[data-dla=aguardando]'); pg.click('#dlLista [data-drota=c]'); u=pg.evaluate('window.__urls.pop()')
  ok(up.parse_qs(up.urlparse(u).query)['destination']==['Rua c, 1'],'pedido antigo: rota pelo endereço sem telefone')
  # Fila continua com o mesmo status
  pg.evaluate("document.querySelector('nav button[data-v=fila]').click()"); pg.wait_for_timeout(200)
  ok('Pedido #01' in pg.inner_text('#fila') and 'Novo' in pg.inner_text('#fila [data-oid=a]'),'Fila mostra o pedido com o status de antes (Novo)')
  # sincronização simulada: refresh na tela de delivery
  pg.evaluate("document.querySelector('nav button[data-v=delivery]').click()"); pg.wait_for_timeout(100)
  pg.screenshot(path='/home/claude/tests/e5_04_fim.png')
  b.close()
finally:
 srv.terminate()
print('\n'.join(res)); print('ERROS JS:',errs or 'nenhum')
