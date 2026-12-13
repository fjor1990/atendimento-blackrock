import json, sys, subprocess, time
from playwright.sync_api import sync_playwright
ROOT=sys.argv[1]; PORT=8123
srv=subprocess.Popen(['python3','-m','http.server',str(PORT),'-d',ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
errs=[]; res=[]
def ok(c,m): res.append(('OK ' if c else 'FALHOU ')+m)
try:
 with sync_playwright() as p:
  b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
  ctx=b.new_context(viewport={'width':390,'height':844},device_scale_factor=2)
  pg=ctx.new_page()
  pg.on('pageerror',lambda e:errs.append(str(e)))
  pg.on('console',lambda m:errs.append('console:'+m.text) if m.type=='error' else None)
  pg.route('**/viacep.com.br/**',lambda r:r.fulfill(status=200,content_type='application/json',body=json.dumps({'cep':'83480-000','logradouro':'Rua das Araucárias','bairro':'Centro','localidade':'Tunas do Paraná','uf':'PR'})))
  pg.route('**/cdnjs.cloudflare.com/**',lambda r:r.abort())
  U=f'http://localhost:{PORT}/index.html'
  pg.goto(U); pg.wait_for_timeout(800)
  # dados antigos: um pedido delivery sem clienteId, com telefone no campo endereço, e S sem "clientes"
  S=json.loads(pg.evaluate("localStorage.getItem('lanchonete_v1')") or 'null')
  if S is None:
   pg.evaluate("document.querySelector('nav button[data-v=home]').click()"); S=None
  pg.evaluate("""()=>{const S=JSON.parse(localStorage.getItem('lanchonete_v1'))||{menu:[{id:'m1',nome:'Bacon Burguer',preco:22,cat:'Lanches'}],orders:[],comandas:[],estoque:[],icons:{},config:{titulo:'Atendimento Black Rock',corTopo:'preto',cliCampos:{endereco:true,bairro:true,loc:true,rotulo:true,cep:true,cidade:true,compl:true,ref:true,obs:true,cpf:true}},seq:{d:'',n:0},seqC:{d:'',n:0}};delete S.clientes;S.config.cliCampos={endereco:true,bairro:true,loc:true,rotulo:true,cep:true,cidade:true,compl:true,ref:true,obs:true,cpf:true};
   S.orders.push({id:'old1',ts:Date.now()-86400000,num:7,dia:'2026-12-01',hora:'19:30',status:'entregue',tipo:'delivery',ref:'Maria',end:'Rua A, 10 - fone 41 99876-5432',itens:[{nome:'X',preco:30,qtd:1,obs:''}],sub:30,taxa:5,total:35,pag:'Pix',rec:0,pago:35,troco:0,obs:''});
   S.orders.push({id:'old2',ts:Date.now()-3600000,num:8,dia:'2026-12-02',hora:'20:00',status:'cancelado',tipo:'delivery',ref:'Maria',end:'99876-5432',itens:[],sub:0,taxa:0,total:20,pag:'A pagar',rec:0,pago:0,troco:0,obs:''});
   localStorage.setItem('lanchonete_v1',JSON.stringify(S))}""")
  before=pg.evaluate("JSON.parse(localStorage.getItem('lanchonete_v1')).orders")
  pg.reload(); pg.wait_for_timeout(800)
  ok(pg.is_visible('.tile.t-cli'),'tile Clientes aparece na tela inicial')
  pg.screenshot(path='/home/claude/tests/01_home.png',full_page=True)
  pg.click('.tile.t-cli'); pg.wait_for_timeout(300)
  ok(pg.is_visible('#v-clientes') and pg.is_hidden('#v-home'),'abre a seção Clientes')
  ok('Nenhum cliente' in pg.inner_text('#cliInfo'),'lista vazia com aviso')
  # novo cliente
  pg.click('#cliNovo'); pg.fill('#cliNome','Maria  da Silva'); pg.fill('#cliTel','41998765432')
  bx='#cliEnds .endBox >> nth=0'
  pg.fill(bx+' >> [data-f=cep]','83480000'); pg.click(bx+' >> [data-cep]'); pg.wait_for_timeout(500)
  ok(pg.input_value(bx+' >> [data-f=rua]')=='Rua das Araucárias' and pg.input_value(bx+' >> [data-f=uf]')=='PR','Buscar CEP preenche rua/bairro/cidade/UF')
  pg.fill(bx+' >> [data-f=num]','120'); pg.fill(bx+' >> [data-f=ref]','Perto da praça')
  pg.click('#cliEndAdd'); b2='#cliEnds .endBox >> nth=1'
  pg.fill(b2+' >> [data-f=rua]','Av. Brasil'); pg.fill(b2+' >> [data-f=num]','5'); pg.fill(b2+' >> [data-f=cidade]','Curitiba')
  pg.check(b2+' >> [data-f=principal]'); pg.wait_for_timeout(100)
  ok(pg.input_value(b2+' >> [data-f=rua]')=='Av. Brasil' and pg.input_value(bx+' >> [data-f=num]')=='120','trocar principal preserva o que foi digitado')
  pg.click('#cliEndAdd')  # endereço vazio deve ser descartado
  pg.screenshot(path='/home/claude/tests/02_form.png',full_page=True)
  pg.click('#cliSalvar'); pg.wait_for_timeout(300)
  ok(pg.is_visible('#cliFicha'),'salvar abre a ficha')
  ficha=pg.inner_text('#cfCorpo')
  ok('1 compra' in ficha,'ficha conta 1 compra (pedido antigo ligado pelo telefone; cancelado não conta)')
  ok('Pedido #07' in ficha and 'Pedido #08' in ficha,'histórico mostra os pedidos antigos')
  pg.screenshot(path='/home/claude/tests/03_ficha.png',full_page=True)
  st=json.loads(pg.evaluate("localStorage.getItem('lanchonete_v1')"))
  c=st['clientes'][0]
  ok(c['nome']=='Maria da Silva' and c['tel']=='41998765432','nome normalizado e telefone só com dígitos')
  ok(len(c['ends'])==2 and [e['principal'] for e in c['ends']]==[False,True],'2 endereços salvos, vazio descartado, principal = Trabalho')
  ok(all(e['lat'] is None and e['lng'] is None for e in c['ends']),'sem coordenadas inventadas')
  ok(c['id'].startswith('c') and len(c['id'])>20 and c['criado']==c['atualizado'],'ID único e datas')
  # editar
  pg.click('#cfEd'); pg.fill('#cliNome','Maria Souza'); pg.wait_for_timeout(50); time.sleep(0.01)
  pg.click('#cliSalvar'); pg.wait_for_timeout(300)
  c2=json.loads(pg.evaluate("localStorage.getItem('lanchonete_v1')"))['clientes'][0]
  ok(c2['nome']=='Maria Souza' and c2['atualizado']>=c2['criado'] and c2['id']==c['id'],'edição mantém ID e atualiza nome/data')
  pg.click('#cfX')
  # duplicado
  pg.click('#cliNovo'); pg.fill('#cliNome','Outra'); pg.fill('#cliTel','(41) 99876-5432'); pg.click('#cliSalvar'); pg.wait_for_timeout(200)
  ok('mesmo telefone' in pg.inner_text('#dlg') or 'Já existe' in pg.inner_text('#dlg'),'avisa telefone duplicado')
  pg.click('#dlgOk'); pg.wait_for_timeout(200)
  ok(pg.is_visible('#cliFicha') and pg.is_hidden('#cliModal') and len(json.loads(pg.evaluate("localStorage.getItem('lanchonete_v1')"))['clientes'])==1,'"Abrir existente" não cria duplicado')
  pg.click('#cfX')
  # segundo cliente sem endereço, telefone sem DDD
  pg.click('#cliNovo'); pg.fill('#cliNome','João Pereira'); pg.fill('#cliTel','36581234'); pg.click('#cliSalvar'); pg.wait_for_timeout(200)
  pg.click('#dlgOk'); pg.wait_for_timeout(200); pg.click('#cfX')
  # busca
  pg.fill('#cliBusca','joao'); pg.wait_for_timeout(100)
  ok(pg.locator('#cliLista [data-cli]').count()==1 and 'João' in pg.inner_text('#cliLista'),'busca por nome sem acento')
  pg.fill('#cliBusca','9876'); pg.wait_for_timeout(100)
  ok(pg.locator('#cliLista [data-cli]').count()==1 and 'Maria' in pg.inner_text('#cliLista'),'busca por parte do telefone')
  pg.fill('#cliBusca',''); pg.wait_for_timeout(100)
  pg.screenshot(path='/home/claude/tests/04_lista.png',full_page=True)
  # persistência
  pg.reload(); pg.wait_for_timeout(600); pg.click('.tile.t-cli'); pg.wait_for_timeout(200)
  ok(pg.locator('#cliLista [data-cli]').count()==2,'clientes continuam após recarregar')
  # excluir
  pg.click('#cliLista [data-cli] >> text=Maria Souza'); pg.click('#cfDel'); pg.wait_for_timeout(150); pg.click('#dlgOk'); pg.wait_for_timeout(200)
  st=json.loads(pg.evaluate("localStorage.getItem('lanchonete_v1')"))
  ok(len(st['clientes'])==1 and st['orders']==before,'excluir apaga só o cadastro; pedidos idênticos')
  # outras telas sem erro
  for v in ['home','pedido','pedatual','fila','comanda','estoque','resumo','cardapio','home']:
   pg.evaluate(f"document.querySelector('nav button[data-v={v}]').click()"); pg.wait_for_timeout(150)
  pg.evaluate("document.querySelector('nav button[data-v=fila]').click()"); pg.wait_for_timeout(150)
  ok(True,'navegou por todas as telas')
  # voltar do celular fecha modal
  pg.evaluate("document.querySelector('nav button[data-v=clientes]').click()"); pg.wait_for_timeout(150)
  pg.click('#cliNovo'); pg.go_back(); pg.wait_for_timeout(300)
  ok(pg.is_hidden('#cliModal') and pg.is_visible('#v-clientes'),'gesto voltar fecha o formulário')
  # modo escuro
  pg.evaluate("""()=>{const S=JSON.parse(localStorage.getItem('lanchonete_v1'));S.config.escuro=true;S.config.cliCampos=S.config.cliCampos;localStorage.setItem('lanchonete_v1',JSON.stringify(S))}""")
  pg.reload(); pg.wait_for_timeout(600); pg.click('.tile.t-cli'); pg.click('#cliLista [data-cli]'); pg.wait_for_timeout(200)
  pg.screenshot(path='/home/claude/tests/05_escuro.png',full_page=True)
  b.close()
finally:
 srv.terminate()
print('\n'.join(res)); print('ERROS JS:',errs or 'nenhum')
