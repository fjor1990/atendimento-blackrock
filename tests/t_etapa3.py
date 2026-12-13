# Etapa 3: cliente no pedido de delivery. Uso: python3 tests/t_etapa3.py <pasta do app>
import json, sys, subprocess, time
from playwright.sync_api import sync_playwright
ROOT=sys.argv[1] if len(sys.argv)>1 else '.'; PORT=8124
srv=subprocess.Popen(['python3','-m','http.server',str(PORT),'-d',ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
errs=[]; res=[]
def ok(c,m): res.append(('OK ' if c else 'FALHOU ')+m)
LS="JSON.parse(localStorage.getItem('lanchonete_v1'))"
SEED={'menu':[{'id':'m1','nome':'Bacon Burguer','preco':22,'cat':'Lanches'}],'orders':[
  {'id':'old1','ts':1764600000000,'num':3,'dia':'2026-12-01','hora':'19:30','status':'entregue','tipo':'delivery','ref':'Ana','end':'Rua Velha 1 / 41 98888-7777','itens':[{'nome':'X','preco':30,'qtd':1,'obs':''}],'sub':30,'taxa':5,'total':35,'pag':'Pix','rec':0,'pago':35,'troco':0,'obs':''}],
 'comandas':[],'estoque':[],'icons':{},'config':{'titulo':'Atendimento Black Rock','corTopo':'preto'},'seq':{'d':'','n':0},'seqC':{'d':'','n':0},
 'clientes':[{'id':'cMARIA','nome':'Maria Souza','tel':'41998765432','obs':'Portão azul','criado':1,'atualizado':1,'ends':[
   {'id':'eCasa','rotulo':'Casa','cep':'83480-000','rua':'Rua das Araucárias','num':'120','bairro':'Centro','cidade':'Tunas do Paraná','uf':'PR','compl':'','ref':'Perto da praça','lat':None,'lng':None,'principal':True},
   {'id':'eTrab','rotulo':'Trabalho','cep':'','rua':'Av. Brasil','num':'5','bairro':'','cidade':'Curitiba','uf':'PR','compl':'','ref':'','lat':-25.1,'lng':-49.1,'principal':False}]}]}
try:
 with sync_playwright() as p:
  b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
  pg=b.new_page(viewport={'width':390,'height':844},device_scale_factor=2)
  pg.on('pageerror',lambda e:errs.append(str(e)))
  pg.route('**/cdnjs.cloudflare.com/**',lambda r:r.abort())
  pg.goto(f'http://localhost:{PORT}/index.html')
  pg.evaluate("s=>localStorage.setItem('lanchonete_v1',JSON.stringify(s))",SEED); pg.reload(); pg.wait_for_timeout(700)
  def addItem():
   pg.evaluate("document.querySelector('nav button[data-v=pedido]').click()"); pg.wait_for_timeout(150)
   pg.click('#cats .chip[data-c=Lanches]'); pg.wait_for_timeout(100); pg.click('#prods .prod'); pg.wait_for_timeout(150)
   pg.evaluate("document.querySelector('nav button[data-v=pedatual]').click()"); pg.wait_for_timeout(150)
  def fechaTicket():
   pg.wait_for_timeout(300); pg.keyboard.press('Escape'); pg.evaluate("document.querySelectorAll('.modal:not(.hide)').forEach(m=>m.classList.add('hide'))")
  # 1) balcão continua igual
  addItem(); pg.fill('#ref','Pedro'); pg.click('#btnFinal'); fechaTicket()
  o=pg.evaluate(LS)['orders'][-1]
  ok(o['tipo']=='balcao' and o['ref']=='Pedro' and 'cli' not in o and 'clienteId' not in o,'pedido balcão sem campos novos')
  ok(pg.is_hidden('#refSug') or pg.inner_text('#refSug')=='','sem sugestões no balcão')
  # 2) delivery com cliente cadastrado, busca por telefone, endereço Trabalho
  addItem(); pg.select_option('#tipo','delivery'); pg.wait_for_timeout(200)
  pg.fill('#ref','9876'); pg.wait_for_timeout(150)
  ok(pg.locator('#refSug .sugBtn').count()==1 and 'Maria Souza' in pg.inner_text('#refSug'),'sugestão ao digitar parte do telefone')
  pg.fill('#ref','mar'); pg.wait_for_timeout(150)
  ok('Maria Souza' in pg.inner_text('#refSug'),'sugestão ao digitar o nome')
  pg.click('#refSug .sugBtn'); pg.wait_for_timeout(150)
  ok(pg.input_value('#ref')=='Maria Souza' and pg.input_value('#telPed')=='(41) 99876-5432' and 'Rua das Araucárias, 120' in pg.input_value('#end'),'selecionar preenche nome, telefone e endereço principal')
  ok(pg.is_visible('#pdCli .pdCliCard') and pg.locator('#pdCli [data-pe]').count()==3,'cartão do cliente com 2 endereços + outro')
  pg.screenshot(path='/home/claude/tests/e3_01_selecionado.png')
  pg.click('#pdCli [data-pe=eTrab]'); pg.wait_for_timeout(100)
  ok('Av. Brasil, 5' in pg.input_value('#end'),'escolher endereço Trabalho')
  pg.fill('#taxa','5'); pg.click('#btnFinal'); fechaTicket()
  o=pg.evaluate(LS)['orders'][-1]
  ok(o['clienteId']=='cMARIA' and o['cli']['nome']=='Maria Souza' and o['cli']['end']['id']=='eTrab' and o['cli']['lat']==-25.1,'pedido guarda clienteId e cópia do endereço com coordenadas')
  ok(o['end'].startswith('Av. Brasil, 5') and 'Tel: (41) 99876-5432' in o['end'],'campo end continua preenchido (com telefone) para impressão/planilha')
  ok(o['total']==27 and o['taxa']==5 and o['pago']==0,'valores calculados como antes')
  idM=o['id']
  # 3) alterar o cadastro não muda o pedido
  pg.evaluate("""()=>{const S=JSON.parse(localStorage.getItem('lanchonete_v1'));const e=S.clientes[0].ends[1];e.rua='Rua Nova';e.num='999';S.clientes[0].nome='Maria S. Lima';localStorage.setItem('lanchonete_v1',JSON.stringify(S))}""")
  pg.reload(); pg.wait_for_timeout(600)
  o=[x for x in pg.evaluate(LS)['orders'] if x['id']==idM][0]
  ok(o['ref']=='Maria Souza' and o['cli']['end']['rua']=='Av. Brasil','histórico preservado após mudar o cadastro')
  # 4) editar o pedido (só a observação) mantém a foto antiga
  pg.evaluate("document.querySelector('nav button[data-v=fila]').click()"); pg.wait_for_timeout(200)
  pg.click(f'[data-ed="{idM}"]'); pg.wait_for_timeout(300)
  ok(pg.input_value('#telPed')=='(41) 99876-5432' and pg.input_value('#end').startswith('Av. Brasil') and 'Tel:' not in pg.input_value('#end'),'edição recarrega telefone e endereço sem duplicar o Tel')
  pg.fill('#obsPed','sem cebola'); pg.click('#btnFinal'); fechaTicket()
  o=[x for x in pg.evaluate(LS)['orders'] if x['id']==idM][0]
  ok(o['cli']['end']['rua']=='Av. Brasil' and o['end'].count('Tel:')==1 and o['obs']=='sem cebola' and o['clienteId']=='cMARIA','edição não troca o endereço histórico nem duplica telefone')
  # 5) endereço avulso sem cadastrar
  addItem(); pg.select_option('#tipo','delivery'); pg.fill('#ref','Carlos'); pg.fill('#telPed','41 91234-5678'); pg.fill('#end','Rua X, 50 - Jardim'); pg.wait_for_timeout(100)
  ok(pg.is_visible('#pdCad'),'botão Cadastrar este cliente aparece')
  pg.click('#btnFinal'); fechaTicket()
  st=pg.evaluate(LS); o=st['orders'][-1]
  ok('clienteId' not in o and o['cli']['tel']=='41912345678' and o['cli']['end'] is None and len(st['clientes'])==1,'endereço avulso sem obrigar cadastro')
  # 6) cliente escolhido + "Outro endereço"
  addItem(); pg.select_option('#tipo','delivery'); pg.fill('#ref','Maria'); pg.wait_for_timeout(150); pg.click('#refSug .sugBtn'); pg.click('#pdCli [data-pe=""]'); pg.fill('#end','Casa da mãe, Rua Y 7'); pg.click('#btnFinal'); fechaTicket()
  o=pg.evaluate(LS)['orders'][-1]
  ok(o['clienteId']=='cMARIA' and o['cli']['end'] is None and o['cli']['endTxt']=='Casa da mãe, Rua Y 7','cliente + endereço diferente só neste pedido')
  # 7) cadastrar cliente durante o atendimento
  addItem(); pg.select_option('#tipo','delivery'); pg.fill('#ref','Bruno Lima'); pg.fill('#telPed','41955554444'); pg.fill('#end','Rua Z, 3'); pg.click('#pdCad'); pg.wait_for_timeout(200)
  ok(pg.input_value('#cliNome')=='Bruno Lima' and pg.input_value('#cliTel')=='(41) 95555-4444','formulário vem preenchido')
  pg.click('#cliSalvar'); pg.wait_for_timeout(300)
  ok(pg.is_hidden('#cliFicha') and pg.is_visible('#pdCli .pdCliCard') and 'Bruno Lima' in pg.inner_text('#pdCli'),'após salvar volta ao pedido com o cliente selecionado')
  pg.click('#btnFinal'); fechaTicket()
  st=pg.evaluate(LS); o=st['orders'][-1]; cb=[c for c in st['clientes'] if c['nome']=='Bruno Lima'][0]
  ok(o['clienteId']==cb['id'] and o['cli']['end']['id']==cb['ends'][0]['id'],'pedido ligado ao cliente recém-cadastrado')
  # 8) mudar o nome digitado desfaz o vínculo
  addItem(); pg.select_option('#tipo','delivery'); pg.fill('#ref','Maria'); pg.wait_for_timeout(150); pg.click('#refSug .sugBtn'); pg.fill('#ref','Outra pessoa'); pg.wait_for_timeout(100)
  ok(pg.is_hidden('#pdCli'),'trocar o nome digitado desfaz a seleção')
  pg.click('#btnLimpar'); pg.wait_for_timeout(200); pg.click('#dlgOk'); pg.wait_for_timeout(200)
  ok(pg.input_value('#telPed')=='' and pg.input_value('#ref')=='','limpar pedido limpa cliente e telefone')
  # 9) pedido antigo editável; ficha conta pedidos
  pg.evaluate("document.querySelector('nav button[data-v=clientes]').click()"); pg.wait_for_timeout(200)
  pg.click('#cliLista [data-cli] >> text=Maria S. Lima'); pg.wait_for_timeout(200)
  ok('2 compras' in pg.inner_text('#cfCorpo'),'ficha conta os 2 pedidos do cliente')
  pg.click('#cfX')
  b.close()
finally:
 srv.terminate()
print('\n'.join(res)); print('ERROS JS:',errs or 'nenhum')
