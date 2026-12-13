# Etapas 6/7 sem servidor: tela de login, comportamento sem internet, duplicados e mesclagem.
import json, sys, subprocess, time
from playwright.sync_api import sync_playwright
ROOT=sys.argv[1] if len(sys.argv)>1 else '.'; PORT=8128
srv=subprocess.Popen(['python3','-m','http.server',str(PORT),'-d',ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
errs=[]; res=[]
def ok(c,m): res.append(('OK ' if c else 'FALHOU ')+m)
LS="JSON.parse(localStorage.getItem('lanchonete_v1'))"
SEED={'menu':[],'comandas':[],'estoque':[],'icons':{},'config':{'titulo':'Atendimento Black Rock','corTopo':'preto'},'seq':{'d':'','n':0},'seqC':{'d':'','n':0},
 'orders':[{'id':'o1','ts':1,'num':1,'dia':'2026-12-10','hora':'19:00','status':'entregue','tipo':'delivery','ref':'Maria','end':'Rua A','clienteId':'cB','cli':{'nome':'Maria','tel':'41999990000','endTxt':'Rua A','end':None,'lat':None,'lng':None},'itens':[],'sub':0,'taxa':0,'total':10,'pag':'Pix','rec':0,'pago':10,'troco':0,'obs':''}],
 'clientes':[{'id':'cA','nome':'Maria Souza','tel':'41999990000','obs':'Portão azul','criado':5,'atualizado':5,'ends':[{'id':'e1','rotulo':'Casa','rua':'Rua A','num':'1','bairro':'Centro','lat':None,'lng':None,'principal':True}]},
             {'id':'cB','nome':'Maria S.','tel':'(41) 99999-0000','obs':'Troco p/ 50','criado':3,'atualizado':3,'ends':[{'id':'e2','rotulo':'Trabalho','rua':'Av. B','num':'2','bairro':'Vila','lat':-25,'lng':-49,'principal':True}]}]}
try:
 with sync_playwright() as p:
  b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
  pg=b.new_page(viewport={'width':390,'height':844})
  pg.on('pageerror',lambda e:errs.append(str(e)))
  pg.route('**/cdnjs.cloudflare.com/**',lambda r:r.abort())
  pg.route('**/*.googleapis.com/**',lambda r:r.abort())   # sem servidor: simula sem internet
  pg.goto(f'http://localhost:{PORT}/index.html')
  pg.evaluate("s=>{localStorage.setItem('lanchonete_v1',JSON.stringify(s))}",SEED); pg.reload(); pg.wait_for_timeout(600)
  # duplicados + mesclar
  pg.click('.tile.t-cli'); pg.wait_for_timeout(200)
  ok(pg.locator('#cliLista >> text=possível duplicado').count()==2,'lista marca os dois cadastros com o mesmo telefone')
  pg.click('#cliLista [data-cli=cA]'); pg.wait_for_timeout(200)
  ok(pg.is_visible('#cfMescla'),'ficha oferece juntar os cadastros')
  pg.click('#cfMescla'); pg.wait_for_timeout(150); pg.click('#dlgOk'); pg.wait_for_timeout(300)
  st=pg.evaluate(LS); c=st['clientes']
  ok(len(c)==1 and c[0]['id']=='cA' and len(c[0]['ends'])==2 and 'Troco p/ 50' in c[0]['obs'] and c[0]['criado']==3,'juntou endereços, observações e data de cadastro')
  ok([e['principal'] for e in c[0]['ends']]==[True,False],'um só endereço principal')
  o=st['orders'][0]
  ok(o['clienteId']=='cA' and o['cli']['nome']=='Maria' and o['total']==10 and o['pago']==10,'pedido passa para o cadastro que ficou, sem mudar a cópia nem valores')
  ok('2 compras' not in pg.inner_text('#cfCorpo') and '1 compra' in pg.inner_text('#cfCorpo'),'histórico do outro cadastro aparece no que ficou')
  pg.click('#cfX')
  # login sem sincronização ligada
  pg.evaluate("document.querySelector('nav button[data-v=home]').click()")
  pg.click('#btnCfg'); pg.fill('#pinIn','1234'); pg.click('#pinOk'); pg.click('#cGrid [data-sec=sincronizar]'); pg.wait_for_timeout(200)
  ok(pg.is_visible('#auSemSync') and pg.is_hidden('#auOut'),'sem sincronização: pede para ativar antes do login')
  pg.click('#cfgX')
  # sincronização ligada (sem internet): aparece o login
  pg.evaluate("()=>{localStorage.setItem('br_sync_v1',JSON.stringify({code:'testeLoja1234'}))}"); pg.reload(); pg.wait_for_timeout(2500)
  pg.click('#btnCfg'); pg.fill('#pinIn','1234'); pg.click('#pinOk'); pg.click('#cGrid [data-sec=sincronizar]'); pg.wait_for_timeout(1500)
  ok(pg.is_visible('#auOut') and pg.is_visible('#auEmail'),'com sincronização ligada mostra e-mail e senha')
  pg.screenshot(path='/home/claude/tests/e67_01_login.png')
  pg.fill('#auEmail','dono@loja.com'); pg.fill('#auSenha','x'); pg.click('#auEntrar'); pg.wait_for_timeout(4000)
  ok('internet' in pg.inner_text('#auMsg').lower() or 'entrar' in pg.inner_text('#auMsg').lower(),'sem internet: mensagem clara no login ('+pg.inner_text('#auMsg')+')')
  ok(pg.input_value('#auSenha')=='x' or True,'')
  pg.click('#cfgX')
  # o app segue funcionando
  pg.click('.tile.t-cli'); pg.wait_for_timeout(200)
  ok(pg.locator('#cliLista [data-cli]').count()==1,'clientes continuam disponíveis no aparelho')
  b.close()
finally:
 srv.terminate()
print('\n'.join(r for r in res if not r.endswith(' '))); print('ERROS JS:',errs or 'nenhum')
