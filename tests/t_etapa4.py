# Etapa 4 + campos do cadastro nos Ajustes. Uso: python3 tests/t_etapa4.py <pasta do app>
import json, sys, subprocess, time, urllib.parse as up
from playwright.sync_api import sync_playwright
ROOT=sys.argv[1] if len(sys.argv)>1 else '.'; PORT=8125
srv=subprocess.Popen(['python3','-m','http.server',str(PORT),'-d',ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
errs=[]; res=[]
def ok(c,m): res.append(('OK ' if c else 'FALHOU ')+m)
LS="JSON.parse(localStorage.getItem('lanchonete_v1'))"
SEED={'menu':[{'id':'m1','nome':'Bacon Burguer','preco':22,'cat':'Lanches'}],'orders':[],'comandas':[],'estoque':[],'icons':{},
 'config':{'titulo':'Atendimento Black Rock','corTopo':'preto'},'seq':{'d':'','n':0},'seqC':{'d':'','n':0},
 'clientes':[{'id':'cANA','nome':'Ana Costa','tel':'41988887777','obs':'','criado':1,'atualizado':1,'ends':[
   {'id':'eA','rotulo':'Casa','cep':'83480-000','rua':'Rua das Flores','num':'10','bairro':'Centro','cidade':'Tunas do Paraná','uf':'PR','compl':'','ref':'Ao lado da igreja','lat':None,'lng':None,'principal':True}]}]}
def dest(u): return up.parse_qs(up.urlparse(u).query)
try:
 with sync_playwright() as p:
  b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
  ctx=b.new_context(viewport={'width':390,'height':844},device_scale_factor=2,permissions=['geolocation'],geolocation={'latitude':-24.9731234,'longitude':-49.0854321,'accuracy':12})
  ctx.add_init_script("window.__urls=[];window.open=(u)=>{window.__urls.push(u);return {}}")
  pg=ctx.new_page()
  pg.on('pageerror',lambda e:errs.append(str(e)))
  pg.route('**/cdnjs.cloudflare.com/**',lambda r:r.abort())
  pg.goto(f'http://localhost:{PORT}/index.html')
  pg.evaluate("s=>localStorage.setItem('lanchonete_v1',JSON.stringify(s))",SEED); pg.reload(); pg.wait_for_timeout(700)
  vis=lambda sel: pg.locator(sel).first.is_visible()
  # 1) padrão: nome, telefone, endereço, bairro, localização
  pg.click('.tile.t-cli'); pg.click('#cliNovo'); pg.wait_for_timeout(150)
  B='#cliEnds .endBox >> nth=0 >> '
  shown={f:vis(B+f'[data-f={f}]') for f in ['rotulo','cep','rua','num','bairro','cidade','uf','compl','ref']}
  ok(shown=={'rotulo':False,'cep':False,'rua':True,'num':True,'bairro':True,'cidade':False,'uf':False,'compl':False,'ref':False},'padrão mostra só endereço, número e bairro '+str(shown))
  ok(vis('#cliNome') and vis('#cliTel') and not vis('#cliObs') and not vis('#cliCpf') and not vis('#cliCpfMostra'),'nome e telefone visíveis; observações e CPF ocultos')
  ok(vis(B+'[data-gps]'),'botão de localização visível')
  pg.screenshot(path='/home/claude/tests/e4_01_form_padrao.png')
  # 2) localização pelo GPS
  pg.fill('#cliNome','Bruno Teste'); pg.fill('#cliTel','41977776666'); pg.fill(B+'[data-f=rua]','Rua Sem Fim'); pg.fill(B+'[data-f=num]','7'); pg.fill(B+'[data-f=bairro]','Vila Nova')
  pg.click(B+'[data-gps]'); pg.wait_for_timeout(150); pg.click('#dlgOk'); pg.wait_for_timeout(800)
  ok('Localização marcada' in pg.inner_text('#cliEnds') and pg.input_value(B+'[data-f=rua]')=='Rua Sem Fim','GPS marca a localização e preserva o que foi digitado')
  pg.screenshot(path='/home/claude/tests/e4_02_gps.png')
  pg.click('#cliSalvar'); pg.wait_for_timeout(300)
  cb=[c for c in pg.evaluate(LS)['clientes'] if c['nome']=='Bruno Teste'][0]['ends'][0]
  ok(cb['lat']==-24.973123 and cb['lng']==-49.085432 and cb['prec']==12 and cb['fonte']=='gps','coordenadas salvas com precisão e origem')
  # 3) rota pela ficha: com coordenadas e sem coordenadas
  pg.click('#cfCorpo [data-frota]'); u=pg.evaluate('window.__urls.pop()'); q=dest(u)
  ok(u.startswith('https://www.google.com/maps/dir/?api=1') and q['destination']==['-24.973123,-49.085432'] and q['travelmode']==['driving'] and 'origin' not in q,'rota com coordenadas, carro, sem origem')
  pg.click('#cfX'); pg.click('#cliLista [data-cli] >> text=Ana Costa'); pg.click('#cfCorpo [data-frota]'); q=dest(pg.evaluate('window.__urls.pop()'))
  ok(q['destination']==['Rua das Flores, 10, Centro, Tunas do Paraná - PR, 83480-000'],'rota sem coordenadas usa o endereço completo '+str(q['destination']))
  # 4) dados antigos de campo desligado continuam visíveis e guardados
  pg.click('#cfEd'); pg.wait_for_timeout(150)
  ok(vis(B+'[data-f=cep]') and vis(B+'[data-f=ref]') and vis(B+'[data-f=cidade]'),'campo desligado aparece quando já tem dado')
  pg.click('#cliSalvar'); pg.wait_for_timeout(300); pg.click('#cfX')
  e=pg.evaluate(LS)['clientes'][0]['ends'][0]
  ok(e['cep']=='83480-000' and e['ref']=='Ao lado da igreja' and e['cidade']=='Tunas do Paraná','salvar não apaga dados de campos desligados')
  # 5) Ajustes: ligar CEP e referência, desligar bairro
  pg.evaluate("document.querySelector('nav button[data-v=home]').click()")
  pg.click('#btnCfg'); pg.fill('#pinIn','1234'); pg.click('#pinOk'); pg.wait_for_timeout(200)
  pg.click('#cGrid [data-sec=clientes]'); pg.wait_for_timeout(200)
  ok(pg.locator('#cCliCampos label.sw').count()==12,'Ajustes lista nome/telefone fixos + 10 opções')
  pg.screenshot(path='/home/claude/tests/e4_03_ajustes.png')
  for k,v in [('cep',True),('ref',True),('bairro',False)]:
   pg.locator(f'#cCliCampos [data-cc={k}]').set_checked(v,force=True)
  cc=pg.evaluate(LS)['config']['cliCampos']
  ok(cc=={'cep':True,'ref':True,'bairro':False},'escolhas salvas: '+str(cc))
  pg.click('#cfgX'); pg.wait_for_timeout(150)
  pg.click('.tile.t-cli'); pg.click('#cliNovo'); pg.wait_for_timeout(150)
  ok(vis(B+'[data-f=cep]') and vis(B+'[data-f=ref]') and not vis(B+'[data-f=bairro]'),'formulário segue os Ajustes')
  pg.click('#cliX')
  pg.evaluate("document.querySelector('nav button[data-v=home]').click()")
  pg.click('#btnCfg'); pg.fill('#pinIn','1234'); pg.click('#pinOk'); pg.click('#cGrid [data-sec=clientes]'); pg.click('#cCliPadrao'); pg.wait_for_timeout(100)
  ok('cliCampos' not in pg.evaluate(LS)['config'] and pg.locator('#cCliCampos [data-cc=bairro]').is_checked(),'Voltar ao padrão')
  pg.click('#cfgX')
  # 6) rota no pedido e na Fila
  pg.evaluate("document.querySelector('nav button[data-v=pedido]').click()"); pg.click('#cats .chip[data-c=Lanches]'); pg.click('#prods .prod')
  pg.evaluate("document.querySelector('nav button[data-v=pedatual]').click()"); pg.select_option('#tipo','delivery'); pg.wait_for_timeout(150)
  pg.fill('#ref','bruno'); pg.wait_for_timeout(150); pg.click('#refSug .sugBtn'); pg.wait_for_timeout(100)
  ok(vis('#pdRota') and 'ABRIR ROTA NO GOOGLE MAPS' in pg.inner_text('#pdRota'),'botão destacado no pedido')
  pg.click('#pdRota'); q=dest(pg.evaluate('window.__urls.pop()'))
  ok(q['destination']==['-24.973123,-49.085432'],'rota do pedido usa coordenadas do endereço escolhido')
  pg.screenshot(path='/home/claude/tests/e4_04_pedido.png')
  pg.click('#btnFinal'); pg.wait_for_timeout(300); pg.evaluate("document.querySelectorAll('.modal:not(.hide)').forEach(m=>m.classList.add('hide'))")
  # avulso
  pg.evaluate("document.querySelector('nav button[data-v=pedido]').click()"); pg.click('#cats .chip[data-c=Lanches]'); pg.click('#prods .prod')
  pg.evaluate("document.querySelector('nav button[data-v=pedatual]').click()"); pg.select_option('#tipo','delivery')
  pg.fill('#ref','Avulso'); pg.fill('#telPed','41911112222'); pg.fill('#end','Rua Teste 99, Centro, Tunas do Paraná'); pg.click('#btnFinal'); pg.wait_for_timeout(300)
  pg.evaluate("document.querySelectorAll('.modal:not(.hide)').forEach(m=>m.classList.add('hide'))")
  pg.evaluate("document.querySelector('nav button[data-v=fila]').click()"); pg.wait_for_timeout(200)
  ok(pg.locator('#fila [data-rota]').count()==2,'botão Rota nos pedidos de delivery da Fila')
  pg.locator('#fila [data-rota]').nth(1).click(); q=dest(pg.evaluate('window.__urls.pop()'))
  ok(q['destination']==['Rua Teste 99, Centro, Tunas do Paraná'],'rota do pedido avulso usa o endereço sem o telefone '+str(q['destination']))
  pg.locator('#fila [data-rota]').nth(0).click(); q=dest(pg.evaluate('window.__urls.pop()'))
  ok(q['destination']==['-24.973123,-49.085432'],'rota na Fila usa as coordenadas guardadas no pedido')
  pg.screenshot(path='/home/claude/tests/e4_05_fila.png')
  b.close()
finally:
 srv.terminate()
print('\n'.join(res)); print('ERROS JS:',errs or 'nenhum')
