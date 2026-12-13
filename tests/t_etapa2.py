# Etapa 2: mapa interno (Leaflet + OSM). Uso: python3 tests/t_etapa2.py <pasta do app>
import json, sys, subprocess, time, base64, urllib.parse as up
from playwright.sync_api import sync_playwright
ROOT=sys.argv[1] if len(sys.argv)>1 else '.'; PORT=8127
srv=subprocess.Popen(['python3','-m','http.server',str(PORT),'-d',ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
errs=[]; res=[]; nom=[]
def ok(c,m): res.append(('OK ' if c else 'FALHOU ')+m)
LS="JSON.parse(localStorage.getItem('lanchonete_v1'))"
PNG=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/5+hHgAHggJ/PchI7wAAAABJRU5ErkJggg==')
SEED={'menu':[],'orders':[],'comandas':[],'estoque':[],'icons':{},'config':{'titulo':'Atendimento Black Rock','corTopo':'preto'},'seq':{'d':'','n':0},'seqC':{'d':'','n':0},
 'clientes':[
  {'id':'cA','nome':'Ana Costa','tel':'41988887777','obs':'','criado':1,'atualizado':1,'ends':[{'id':'eA','rotulo':'Casa','cep':'','rua':'Rua das Flores','num':'10','bairro':'Centro','cidade':'Tunas do Paraná','uf':'PR','compl':'','ref':'','lat':-24.9731,'lng':-49.0854,'principal':True}]},
  {'id':'cB','nome':'Bia Lima','tel':'41977776666','obs':'','criado':1,'atualizado':1,'ends':[{'id':'eB','rotulo':'Casa','cep':'','rua':'Rua Sem Ponto','num':'5','bairro':'Vila','cidade':'Tunas do Paraná','uf':'PR','compl':'','ref':'','lat':None,'lng':None,'principal':True},
                                                                                       {'id':'eB2','rotulo':'Trabalho','cep':'','rua':'Av. Central','num':'99','bairro':'Centro','cidade':'Tunas do Paraná','uf':'PR','compl':'','ref':'','lat':-24.9700,'lng':-49.0800,'principal':False}]},
  {'id':'cC','nome':'Caio Sem GPS','tel':'41966665555','obs':'','criado':1,'atualizado':1,'ends':[]}]}
def nomin(route):
 nom.append((time.time(),route.request.url))
 route.fulfill(status=200,content_type='application/json',body=json.dumps([{'lat':'-24.9755','lon':'-49.0911','display_name':'Rua Sem Ponto, Vila, Tunas do Paraná, PR, Brasil'}]))
try:
 with sync_playwright() as p:
  b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
  ctx=b.new_context(viewport={'width':390,'height':844},device_scale_factor=2)
  ctx.add_init_script("window.__urls=[];window.open=(u)=>{window.__urls.push(u);return {}}")
  pg=ctx.new_page(); pg.on('pageerror',lambda e:errs.append(str(e)))
  pg.route('**/cdnjs.cloudflare.com/**',lambda r:r.abort())
  pg.route('**/tile.openstreetmap.org/**',lambda r:r.fulfill(status=200,content_type='image/png',body=PNG))
  pg.route('**/nominatim.openstreetmap.org/**',nomin)
  pg.goto(f'http://localhost:{PORT}/index.html')
  pg.evaluate("s=>localStorage.setItem('lanchonete_v1',JSON.stringify(s))",SEED); pg.reload(); pg.wait_for_timeout(700)
  ok(pg.evaluate("typeof L")=='undefined','Leaflet só carrega quando o mapa é aberto')
  # 1) mapa de todos os clientes
  pg.click('.tile.t-cli'); pg.click('#cliMapa'); pg.wait_for_timeout(900)
  ok(pg.is_visible('#mapaModal') and pg.locator('#mapaBox .mPin').count()==2,'mapa mostra os 2 endereços com localização (sem inventar os outros)')
  ok('OpenStreetMap' in pg.inner_text('#mapaBox .leaflet-control-attribution'),'créditos do OpenStreetMap visíveis')
  ok('2 endereço(s)' in pg.inner_text('#mapaInfo') and '1 cliente(s) sem localização' in pg.inner_text('#mapaInfo'),'informa quantos estão sem localização')
  pg.locator('#mapaBox .mPin').first.click(); pg.wait_for_timeout(300)
  pop=pg.inner_text('#mapaBox .leaflet-popup-content')
  ok('📞' in pop and ('Ana Costa' in pop or 'Bia Lima' in pop),'tocar no marcador mostra nome, telefone e endereço')
  pg.screenshot(path='/home/claude/tests/e2_01_todos.png')
  pg.click('#mapaBox .leaflet-popup-content [data-mf]'); pg.wait_for_timeout(300)
  ok(pg.is_hidden('#mapaModal') and pg.is_visible('#cliFicha'),'botão Ficha no balão abre a ficha')
  pg.click('#cfX')
  # 2) ver no mapa a partir da ficha (centraliza)
  pg.click('#cliLista [data-cli] >> text=Bia Lima'); pg.click('#cfCorpo [data-fmapa=eB2]'); pg.wait_for_timeout(700)
  c=pg.evaluate("(()=>{return null})()")
  ok('Av. Central' in pg.inner_text('#mapaBox .leaflet-popup-content'),'Ver no mapa centraliza no endereço do cliente')
  pg.click('#mapaX')
  # 3) marcar endereço sem localização: busca + confirmar
  pg.click('#cliLista [data-cli] >> text=Bia Lima'); pg.click('#cfEd'); pg.wait_for_timeout(200)
  B='#cliEnds .endBox >> nth=0 >> '
  pg.click(B+'[data-gmap]'); pg.wait_for_timeout(700)
  ok(pg.is_visible('#mapaBusca') and 'Rua Sem Ponto, 5' in pg.input_value('#mapaQ'),'busca vem preenchida com o endereço')
  ok(pg.is_disabled('#mapaOk') and pg.locator('#mapaBox .mPin').count()==0,'sem marcador e sem confirmar até você escolher o local')
  ok(len(nom)==0,'nenhuma busca automática (sem autocompletar)')
  pg.click('#mapaBt'); pg.wait_for_timeout(400)
  ok(len(nom)==1 and 'countrycodes=br' in nom[0][1],'busca só ao tocar em Buscar')
  pg.click('#mapaRes [data-mr]'); pg.wait_for_timeout(300)
  ok(pg.locator('#mapaBox .mPin').count()==1 and not pg.is_disabled('#mapaOk'),'resultado coloca o marcador para conferir')
  pg.click('#mapaBt'); pg.wait_for_timeout(300)
  ok(len(nom)==1,'mesma busca usa o cache (sem novo pedido)')
  pg.fill('#mapaQ','Rua Sem Ponto Tunas'); pg.click('#mapaBt'); pg.wait_for_timeout(1500)
  ok(len(nom)==2 and nom[1][0]-nom[0][0]>=1.0,'respeita 1 pedido por segundo')
  pg.click('#mapaRes [data-mr]'); pg.wait_for_timeout(200)
  # arrastar o marcador
  box=pg.locator('#mapaBox .mPin').bounding_box(); x=box['x']+15; y=box['y']+38
  pg.mouse.move(x,y); pg.mouse.down(); pg.mouse.move(x+40,y+30,steps=8); pg.mouse.up(); pg.wait_for_timeout(300)
  info=pg.inner_text('#mapaInfo')
  ok('Marcado em' in info and '-24.97550, -49.09110' not in info,'arrastar o marcador corrige a posição')
  pg.screenshot(path='/home/claude/tests/e2_02_marcar.png')
  pg.click('#mapaOk'); pg.wait_for_timeout(300)
  ok(pg.is_hidden('#mapaModal') and 'Localização marcada' in pg.inner_text('#cliEnds .endBox >> nth=0') and pg.input_value(B+'[data-f=rua]')=='Rua Sem Ponto','confirmar volta ao formulário com o local marcado')
  pg.click('#cliSalvar'); pg.wait_for_timeout(300); pg.click('#cfX')
  e=[c for c in pg.evaluate(LS)['clientes'] if c['id']=='cB'][0]['ends'][0]
  ok(e['fonte']=='mapa' and abs(e['lat']+24.9755)<0.01 and abs(e['lng']+49.0911)<0.01 and (e['lat'],e['lng'])!=(-24.9755,-49.0911),'coordenada salva é a do marcador arrastado')
  # 4) tocar no mapa para marcar (cliente novo)
  pg.click('#cliNovo'); pg.fill('#cliNome','Dani'); pg.fill('#cliTel','41955554444'); pg.click(B+'[data-gmap]'); pg.wait_for_timeout(600)
  bb=pg.locator('#mapaBox').bounding_box(); pg.mouse.click(bb['x']+bb['width']/2,bb['y']+bb['height']/2); pg.wait_for_timeout(300)
  ok(pg.locator('#mapaBox .mPin').count()==1 and not pg.is_disabled('#mapaOk'),'tocar no mapa marca o endereço')
  pg.click('#mapaX'); pg.wait_for_timeout(100)
  ok('Localização não marcada' in pg.inner_text('#cliEnds'),'fechar sem confirmar não salva nada')
  pg.click('#cliX')
  # 5) voltar do celular fecha o mapa
  pg.click('#cliMapa'); pg.wait_for_timeout(400); pg.go_back(); pg.wait_for_timeout(300)
  ok(pg.is_hidden('#mapaModal'),'gesto voltar fecha o mapa')
  b.close()
finally:
 srv.terminate()
print('\n'.join(res)); print('ERROS JS:',errs or 'nenhum')
