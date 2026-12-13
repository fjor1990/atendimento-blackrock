# Clientes e Delivery — Análise técnica e plano de alterações

Branch de trabalho: `feature/clientes-delivery` (criada a partir de `main`, commit `db14ccc`).
Nada foi alterado no código ainda. Nenhum deploy, nenhuma alteração no Firebase.

**Decisões aprovadas (13/12/2026):** clientes na coleção separada `lojas/{codigo}/cli`; login por **e-mail e senha** (contas criadas pelo dono no Firebase); trabalho nesta branch, sem merge no `main` até aprovação.

---

## 1. Como o sistema funciona hoje

| Item | Situação atual |
|---|---|
| Estrutura | Um único `index.html` (~1,25 MB, 3.188 linhas; 32 linhas são imagens em base64). CSS em 11–544, HTML em 545–1022, JS em 1023–3186, tudo dentro de uma IIFE. |
| Estado | Objeto global `S` = `{menu, orders, comandas, estoque, icons, config, seq, seqC, seqT, turno, meta}`, salvo inteiro no `localStorage` por `save()` (l. 1100). `migra()` (l. 1082) normaliza dados antigos. |
| Navegação | `<section id="v-...">` + barra `<nav>` com `data-v`; `vaiPara(v)` (l. 1157). Tela inicial = `#v-home` com blocos `.tile` (l. 561–571). |
| Pedido | `montaDados()` (l. 1541) monta `{tipo, ref, end, itens, sub, taxa, total, pag, rec, pago, troco, obs}`. Em edição faz `Object.assign(o, dados)` (l. 1559) — **campos extras do pedido são preservados**. |
| Delivery hoje | `#tipo = delivery` mostra `#boxEnd` com `#end` ("Endereço / telefone", texto livre) e `#taxa`. `#ref` = nome do cliente. |
| Status | `o.status`: `novo → preparo → pronto → entregue` (+ `cancelado`). Marcar `entregue` encerra o pedido e abre o recebimento (`abrePgto`, l. 2006). Relatórios filtram por `status`. |
| Sincronização | Firestore em `lojas/{codigo}/d/{tipo~id}`, um documento por unidade: `{t, k, j (JSON), u}`. `syUnits()` gera todas as unidades a partir de `S`; `syPush()` compara hashes com `SY.known` e grava/apaga; `syOnSnap()` aplica mudanças remotas via `syApply()`/`syRemove()`; `syRefresh()` re-renderiza. Persistência offline do Firestore ativada (`enablePersistence`). Última gravação vence (por documento). |
| Outros usos de `ref`/`end` | Comprovante/impressão (l. 1613), lista da Fila (l. 1988), exportação Excel (l. 2585), planilha Google via Apps Script (`shHook`), backup JSON (exporta `S` inteiro). |
| Publicação | GitHub Pages **e** um workflow (`.github/workflows/firebase-hosting-merge.yml`) que **publica no Firebase Hosting a cada push no `main`**. As regras do Firestore não são publicadas por esse workflow. |

## 2. Riscos encontrados (importantes para o desenho)

1. **Aparelho com versão antiga apaga tipos que não conhece.** Em `syOnSnap()` (l. 3100–3105) o documento recebido é marcado em `SY.known` mesmo quando `syApply()` ignora o tipo. Em seguida `syPush()` (l. 3055–3060) vê que aquele id não existe em `syUnits()` e **apaga o documento na nuvem**. Ou seja: se eu criar o tipo `clientes` dentro de `lojas/{codigo}/d`, qualquer celular que ainda esteja com a versão antiga (cache do GitHub Pages dura ~10 min, mas um aparelho fechado pode ficar dias sem atualizar) **apaga todos os clientes**.
2. **Qualquer push no `main` vai para produção** (Firebase Hosting). Todo o trabalho fica na branch; merge só com sua aprovação.
3. **`status = 'entregue'` é financeiro**: encerra o pedido e dispara o recebimento. O status de entrega do motoboy precisa ser um campo separado, senão "saiu para entrega"/"entregue" mexe no fluxo de pagamento e nos relatórios.
4. **Dados pessoais já estão expostos hoje.** As regras permitem `read` e `delete` para qualquer pessoa que saiba o código da loja, e os pedidos já guardam nome e endereço/telefone (`ref`/`end`). O código (12 caracteres aleatórios) é difícil de adivinhar, mas circula entre aparelhos, backups e prints — não é autenticação.
5. **Última gravação vence por documento.** Se dois aparelhos alteram o mesmo pedido quase ao mesmo tempo (ex.: caixa recebe pagamento enquanto o motoboy marca "saiu"), uma alteração pode sobrescrever a outra.
6. **`uid()` é fraco para vários aparelhos** (`Date.now()` + 4 caracteres aleatórios). Para clientes usarei `crypto.randomUUID()`.
7. **Backup JSON exporta `S` inteiro** — com clientes, o arquivo de backup passa a conter dados pessoais (LGPD).

## 3. Decisões de desenho propostas

### 3.1 Onde ficam os clientes — **subcoleção própria** (recomendado)

`lojas/{codigo}/cli/{clienteId}` em vez de um novo tipo dentro de `/d`.

- Resolve o risco 1: aparelhos antigos escutam só `/d` e nunca enxergam (nem apagam) clientes.
- Permite proteger clientes com autenticação **desde o primeiro dia**, sem bloquear os aparelhos antigos que ainda usam `/d` com as regras atuais. (Regras do Firestore não filtram documentos: se `/d` tivesse documentos de cliente protegidos, a escuta da coleção inteira falharia para todos os aparelhos não autenticados.)
- Mesmo formato de documento `{t:'cli', k, j, u}` e o mesmo padrão de hash/known do `SY` — reaproveito `syHash`, `syStatus`, a persistência offline e o fluxo de reconexão; só a referência da coleção muda (`SY.refCli`).
- A estrutura `lojas/{codigo}/d` continua idêntica.

Alternativa (se você preferir manter tudo em `/d`): só pode ser ligada depois de **todos** os aparelhos estarem atualizados, e exige proteger `/d` inteira com login antes do primeiro cliente real.

### 3.2 Modelo de dados

```js
// S.clientes[]  (novo; migra() cria [] se não existir)
{ id, nome, tel /* só dígitos */, cpf /* opcional, desligado por padrão */, obs,
  criado, atualizado,
  ends: [{ id, rotulo:'Casa'|'Trabalho'|'Outro', cep, rua, num, bairro, cidade, uf,
           compl, ref, lat:null|number, lng:null|number, fonte:'mapa'|'gps'|null, principal:bool }] }

// Pedido de delivery — campos NOVOS, os atuais continuam iguais
o.ref, o.end           // mantidos e preenchidos como hoje (impressão, planilha, Excel, versões antigas)
o.clienteId            // opcional
o.cli = { nome, tel, end:{...cópia do endereço usado...}, lat, lng }   // foto do momento do pedido
o.ent = { st:'aguardando'|'saiu'|'entregue', saiu:ts, entregue:ts }    // NÃO mexe em o.status
```

- Pedidos antigos sem `cli`/`ent` continuam funcionando; a tela de Delivery trata `ent` ausente como "aguardando".
- Histórico do cliente = pedidos com `clienteId` + pedidos antigos cujo telefone bate (somente leitura).
- Excluir cliente apaga só o cadastro; pedidos mantêm `o.cli` e `o.ref/o.end`.
- Anti-duplicação: telefone normalizado é a chave de busca. Ao salvar, se já existir cliente com o mesmo telefone, o app oferece abrir o existente. Após sincronizar, duplicados criados offline em dois aparelhos aparecem com aviso "possível duplicado — mesclar".
- CPF: recomendo **não coletar** (não é necessário para entrega; LGPD pede o mínimo). Deixo o campo oculto atrás de uma opção nos Ajustes.

### 3.3 Mapa (Leaflet + OpenStreetMap)

- Leaflet copiado para `vendor/` (como já é feito com o Firebase), para abrir sem internet; os mapas em si precisam de internet.
- Créditos do OpenStreetMap sempre visíveis; nada de baixar tiles em lote/antecipadamente.
- Coordenadas só existem quando confirmadas: clique no mapa, arrastar marcador, ou "usar minha localização" (com permissão do navegador). Sem confirmação, `lat/lng = null`.
- CEP → rua/bairro/cidade via ViaCEP (não fornece coordenadas).
- Busca de endereço no mapa (Nominatim) **apenas ao tocar em "Localizar"**, nunca durante a digitação, com cache — a política do Nominatim proíbe autocomplete e limita a 1 requisição/s somando todos os usuários. O resultado só vira coordenada depois que você confirma o marcador.

### 3.4 Google Maps

`https://www.google.com/maps/dir/?api=1&destination=LAT,LNG&travelmode=driving` (ou `destination=` endereço completo codificado quando não houver coordenadas). Sem `origin`: o Google usa a localização do aparelho. Sem API Key. Abre o app no celular ou o navegador no computador.

### 3.5 Segurança (Etapa 7) — migração em fases

| Fase | O que muda | Aparelhos antigos |
|---|---|---|
| F0 (hoje) | Nada | Funcionam |
| F1 | App ganha login (Firebase Authentication — e-mail e senha, contas criadas pelo dono). Novas regras **acrescentam** `/cli` e `/membros` protegidos por login + participação na loja; `/d` fica como está. Clientes só com dados de teste. | Funcionam |
| F2 | Quando todos os aparelhos estiverem atualizados e logados: `/d` passa a exigir membro da loja para ler/gravar/excluir. A partir daqui pode usar dados reais. | Param de sincronizar (continuam funcionando localmente) |

Esboço das regras (será testado no Emulador do Firestore antes de qualquer publicação):

```
match /lojas/{loja} {
  function membro() { return request.auth != null &&
    exists(/databases/$(database)/documents/lojas/$(loja)/membros/$(request.auth.uid)); }
  function dono() { return request.auth != null &&
    get(/databases/$(database)/documents/lojas/$(loja)/membros/$(request.auth.uid)).data.papel == 'dono'; }

  match /membros/{uid} { allow read: if membro(); allow write: if dono(); }
  match /pedidosAcesso/{uid} { allow create: if request.auth.uid == uid; allow read, delete: if dono(); }
  match /cli/{doc} { allow read, delete: if membro();
                     allow create, update: if membro() && /* mesmo formato t,k,j,u */ true; }
  match /d/{doc} { /* F1: regra atual sem mudanças | F2: troca "if true" por "if membro()" */ }
}
```

- O primeiro "dono" é criado por você manualmente no Console do Firebase (assim ninguém que saiba o código consegue se declarar dono).
- Novo aparelho: faz login → cria pedido de acesso → o dono aprova nos Ajustes.
- Não existe regra que deixe uma loja ver outra: tudo é casado pelo `{loja}` do caminho.
- Nada é publicado no Firebase por mim.

## 4. Ordem de implementação

Cada etapa = um commit separado na branch, com lista de arquivos e testes. Você revisa antes da próxima.

1. **Clientes (local)** — tela CLIENTES na tela inicial, cadastro/edição/busca/exclusão, endereços múltiplos, histórico e contagem de compras. Dados só no aparelho.
2. **Pedido ↔ cliente** — busca com sugestões em `#ref` quando DELIVERY, escolher endereço, cadastrar na hora ou usar endereço avulso; `clienteId` + `o.cli`; `o.ref/o.end` continuam preenchidos.
3. **Google Maps** — botão "ABRIR ROTA NO GOOGLE MAPS" no cliente, no pedido e no comprovante.
4. **Delivery** — nova seção com abas Aguardando / Saiu / Entregues, usando só `o.ent`.
5. **Mapa** — Leaflet no cadastro de endereço e mapa geral de clientes.
6. **Sincronização de clientes** — `/cli` com o mesmo mecanismo do `SY`, ligada somente com login (F1).
7. **Segurança** — login, membros, regras + testes no emulador. Publicação F1/F2 feita por você.
8. **Testes finais** — checklist da Etapa 9.

Arquivos previstos: `index.html` (alterações incrementais), `vendor/leaflet.js`, `vendor/leaflet.css`, `vendor/firebase-auth-compat.js` (mesma versão 10.14.1 já usada), `firestore.rules` (proposta, sem publicar), `tests/` (testes de regras e de interface).

## 5. Como vou testar

- Interface: o app aberto num navegador automatizado aqui, com dados de teste: cadastro, endereços, seleção de cliente no pedido, pedidos antigos (backup sem campos novos), edição, cancelamento, impressão, comprovante, estoque, comandas, relatórios e exportação — conferindo que totais e pagamentos não mudam.
- Sincronização: dois "aparelhos" (duas sessões) contra o Emulador do Firebase, incluindo offline → reconexão e um aparelho com a versão antiga, para comprovar que ele não apaga clientes.
- Regras: testes automatizados no Emulador (membro lê/grava; não-membro e outra loja são bloqueados; `/d` intacto na F1).
- O que só você consegue testar: celulares reais, impressora, GPS e Google Maps no aparelho.

---

## Andamento

### Etapa 1 — Cadastro de clientes (concluída na branch)

- `index.html`: bloco **Clientes** na tela inicial; seção `#v-clientes` (lista + busca por nome ou telefone); ficha do cliente (telefone, observações, compras, última compra, datas, endereços, histórico); formulário com vários endereços (Casa/Trabalho/Outro, principal, CEP com busca no ViaCEP, rua, número, bairro, cidade, UF, complemento, referência); CPF só aparece se tocar em “Informar CPF”; exclusão com confirmação.
- Dados em `S.clientes` (somente neste aparelho; **não** entram na sincronização ainda). `migra()` cria a lista em dados antigos; ativar a sincronização não apaga os clientes locais.
- Histórico: pedidos com `clienteId` (Etapa 3) e, nos pedidos antigos, os que têm o mesmo telefone (últimos 8 dígitos) no campo “Endereço / telefone”. Cancelados e testes não contam como compra.
- Telefone duplicado: avisa e oferece abrir o cadastro existente.
- Coordenadas ficam `null` até serem marcadas no mapa (Etapa 5).
- Nenhuma função existente de pedido, pagamento, estoque, comanda, impressão ou relatório foi alterada.
- Atenção (LGPD): o backup JSON agora inclui os clientes.
- Teste automatizado: `tests/t_etapa1.py` (21 verificações, todas OK). `firebase.json` passou a ignorar `tests/**` na publicação.

### Etapa 3 — Cliente no pedido de delivery (concluída na branch)

- Em **Delivery**, o campo “Nome do cliente” busca clientes por nome ou telefone, com sugestões durante a digitação (o campo de telefone também sugere).
- Ao escolher: preenche nome, telefone e endereço principal; um cartão mostra o cliente, as compras e botões para escolher **Casa / Trabalho / Outro endereço** (este vale só para o pedido).
- Novo campo **Telefone / WhatsApp**; o campo antigo virou **Endereço de entrega**.
- **＋ Cadastrar este cliente** abre o cadastro já preenchido e, ao salvar, volta ao pedido com o cliente selecionado.
- Endereço avulso funciona sem cadastrar ninguém.
- Novos campos no pedido: `clienteId` e `cli = {nome, tel, endTxt, end (cópia do endereço), lat, lng}`. `ref` e `end` continuam preenchidos como antes (o telefone é acrescentado ao `end` como “Tel: …”), então comprovante, impressão, Fila, Excel e planilha Google funcionam sem mudança.
- Editar um pedido mantém a cópia do endereço da época, mesmo que o cadastro tenha mudado.
- Balcão não ganhou nada novo. Valores, pagamentos e status não foram tocados.
- Teste automatizado: `tests/t_etapa3.py` (22 verificações OK); `tests/t_etapa1.py` continua 21/21.

### Etapa 4 — Rota no Google Maps + campos do cadastro nos Ajustes (concluída na branch)

- **Campos do cadastro** (pedido da loja): por padrão o cadastro pede só **nome, telefone, endereço (rua e número), bairro e localização**. Em **Ajustes → Cadastro de clientes** há chaves para ligar/desligar: endereço, bairro, localização, identificação (Casa/Trabalho/Outro), CEP com busca, cidade e estado, complemento, ponto de referência, observações e CPF. Nome e telefone são fixos. “Voltar ao padrão” restaura. Desligar um campo só o esconde; se um cliente já tem dado nesse campo, ele aparece e é preservado. A escolha fica em `S.config.cliCampos`, por aparelho (não sincroniza ainda, para não esbarrar no problema das versões antigas).
- **Localização**: botão “📡 Usar localização atual” em cada endereço, com aviso para usar só no endereço do cliente, autorização do navegador, precisão em metros e aviso se for baixa. Nada de coordenada inventada. O mapa vem na próxima etapa.
- **Rota**: `https://www.google.com/maps/dir/?api=1&destination=…&travelmode=driving`, sem `origin` (o Google usa a localização atual) e sem chave de API. Usa as coordenadas quando existem; senão, o endereço completo (sem “Ref.” e sem telefone).
- Botões: **🗺 ABRIR ROTA NO GOOGLE MAPS** (azul, destacado) no pedido de delivery; **🗺 Abrir rota** em cada endereço da ficha; **🗺 Ver rota** no endereço com localização; **🗺 Rota** nos pedidos de delivery da Fila (único acréscimo feito na Fila).
- Testes: `tests/t_etapa4.py` (18 verificações OK, com GPS simulado e conferência das URLs); Etapas 1 (21) e 3 (22) continuam OK.

### Etapa 5 — Gestão de entregas (concluída na branch)

- Bloco **Delivery** na tela inicial (lado a lado com Clientes), com contador de entregas pendentes.
- Tela **Entregas** com abas **Aguardando / Saiu para entrega / Entregues** e contadores.
- Cada cartão: pedido e cliente, telefone (toque para ligar), endereço (selo GPS quando tem localização), horário do pedido, de saída e de entrega, valor da entrega, total e situação do pagamento, status do pedido.
- Botões: **Saiu para entrega → Entregue**, **Voltar / Desfazer**, **🗺 Rota**, **📍 Localização** (abre o ponto marcado; passa para o mapa interno na próxima etapa) e **🧾 Pedido**.
- O andamento fica só em `o.ent = {st, saiu, entregue}`. **`o.status`, valores e pagamento não são alterados** (o teste compara o pedido inteiro antes/depois). Marcar “Entregue” aqui não abre o recebimento; isso continua na Fila como antes.
- Lista: delivery de hoje + pendentes de ontem; sem balcão, comandas e cancelados. Pedidos antigos sem `o.ent` entram como “Entregue” se o pedido já estava entregue, senão “Aguardando”.
- O campo `ent` vai junto com o pedido na sincronização atual (versões antigas preservam o campo ao editar o pedido).
- Teste: `tests/t_etapa5.py` (17 verificações OK); Etapas 1, 3 e 4 continuam OK.

### Etapa 2 — Mapa interno com Leaflet + OpenStreetMap (concluída na branch)

- `vendor/leaflet.js`, `vendor/leaflet.css` (Leaflet 1.9.4, licença em `vendor/LEAFLET-LICENSE.txt`). Carregados só quando o mapa é aberto, a partir do próprio site (funcionam sem internet; as imagens do mapa precisam de internet, e o app avisa quando estiver offline).
- **Marcar no mapa** (formulário do cliente, em cada endereço): tocar no mapa marca, arrastar o marcador corrige, **Minha localização** usa o GPS com autorização, **Buscar** procura o endereço no Nominatim (só ao tocar, com cache, no máximo 1 pedido por segundo, somente Brasil) e coloca o marcador para você conferir. Nada é salvo sem tocar em **Confirmar local**; fechar não salva.
- **Mapa de clientes** (botão 🗺 Mapa na tela Clientes): todos os endereços com localização; o principal em laranja; tocar no marcador mostra nome, telefone, endereço, **Ficha** e **Rota**; informa quantos clientes estão sem localização; **Ver todos** e **Onde estou**.
- **Ver no mapa** na ficha centraliza no endereço escolhido.
- **📍 Localização** na tela de entregas abre o ponto no mapa interno, com **Abrir rota**.
- Créditos “© OpenStreetMap” sempre visíveis; sem download em lote de imagens. A última posição do mapa fica guardada no aparelho para a próxima abertura.
- Teste: `tests/t_etapa2.py` (20 verificações OK, com imagens do mapa e Nominatim simulados); demais etapas continuam OK.

### Etapas 6 e 7 — Login, clientes na nuvem e regras de segurança (código pronto na branch; falta rodar no emulador)

**No app**
- Ajustes → Sincronizar aparelhos ganhou **Login da loja (clientes)**: e-mail e senha, “Esqueci a senha”, Sair.
- Depois do login: “👑 Dono”, “✅ Membro” ou “⏳ não aprovado” (com botão **Pedir acesso ao dono**). O dono vê **Pedidos de acesso** (Aprovar/Recusar) e **Logins com acesso** (Remover).
- Clientes sincronizam em `lojas/{codigo}/cli/{clienteId}` (mesmo formato `{t,k,j,u}` e mesmo mecanismo de hash/known do `SY`), somente com login de membro. Sem login, ficam só no aparelho. A escolha de campos do cadastro (Ajustes) também sincroniza (`cli/_campos`).
- Primeira conexão junta (não substitui): clientes locais sobem, os da nuvem descem. Exclusões feitas em outro aparelho enquanto este estava offline são aplicadas na reconexão.
- **Duplicados**: mesmo telefone em dois cadastros (ex.: criados offline em aparelhos diferentes) aparecem como “possível duplicado”; a ficha oferece **Juntar com este cadastro** (junta endereços e observações e passa os pedidos para o cadastro que fica — só o `clienteId`; a cópia do endereço e os valores do pedido não mudam).
- Funciona offline: persistência do Firestore já existente + último papel conhecido guardado no aparelho.
- Pedidos, comandas, cardápio e estoque continuam exatamente como antes (só o código da loja).

**Regras**
- `firestore.rules` = **Fase 1** (pode publicar com os aparelhos atuais): `/d` idêntico ao atual; `/cli`, `/membros`, `/acesso` exigem login e aprovação; nenhuma loja enxerga outra; ninguém se autoaprova; o dono não cria outro dono pelo app nem remove o registro de dono.
- `firestore.fase2.rules` = **Fase 2**: fecha também o `/d` para quem não for membro. Publicar só quando todos os aparelhos estiverem atualizados e com login aprovado.

**Testes**
- Aqui: `tests/t_etapa67_ui.py` (10 OK: login, sem internet, duplicados e junção) + todas as etapas anteriores OK.
- Emulador (pronto para rodar — ver `tests/regras/LEIA-ME.md`): `regras.test.mjs` (regras fase 1 e 2) e `sync.test.mjs` (dono + funcionário em tempo real, offline/reconexão sem duplicar, exclusão, pedido e aprovação de acesso, e um aparelho com a versão antiga do app que **não** apaga os clientes). Não rodou aqui porque o download do emulador (`storage.googleapis.com`) está bloqueado neste ambiente.

**Passo a passo no Console do Firebase (só depois dos testes no emulador)**
1. Authentication → Método de login → ativar **E-mail/senha**.
2. Authentication → Usuários → **Adicionar usuário** (a sua conta de dono e as dos funcionários). Copie o **UID** da sua conta.
3. Firestore → Dados → criar o documento `lojas/{codigo da loja}/membros/{seu UID}` com os campos `papel` = `dono` e `email` = seu e-mail. (Os funcionários entram pedindo acesso pelo app e você aprova.)
4. Firestore → Regras → colar o conteúdo de `firestore.rules` (Fase 1) → **Publicar**.
5. Publicar o app (merge no `main`) e atualizar todos os aparelhos; entrar com o login em cada um.
6. Só depois: publicar `firestore.fase2.rules` e, então, começar a usar dados reais de clientes.
