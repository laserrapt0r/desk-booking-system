# Guia do administrador – Reserva de Mesas

Este guia descreve a **administração dentro do aplicativo**. Ele se destina
a usuários com permissões de administração e está disponível no sistema em **Ajuda**.
(A documentação técnica de operação – instalação, servidor, backup – não faz
parte do aplicativo e fica com a equipe técnica responsável pela operação.)

Todas as seções são acessadas pelo item de menu **Administração**.

---

## 1. Visão geral

O painel mostra indicadores (usuários, áreas ativas, mesas, reservas de hoje)
e contém links para todas as seções de administração.

## 2. Gerenciamento de usuários

- **Criar usuários locais**: nome de usuário, nome de exibição, e-mail (opcional, com verificação do formato),
  senha (mínimo de 10 caracteres; armazenada exclusivamente como hash) e funções.
- **Editar**: alterar nome de exibição, e-mail (ambos somente em contas locais; nas demais, vêm do AD),
  funções e status ativo; para contas locais, é possível definir uma **nova senha**
  (redefinição de senha). Nesse caso, todas as
  sessões em andamento da conta são encerradas.
- Os **usuários do AD** aparecem automaticamente após o primeiro login. As senhas e os
  dados cadastrais são gerenciados pelo Active Directory; as funções são atribuídas pelo
  mapeamento de grupos do AD (veja abaixo).
- Não é possível excluir nem desativar a própria conta.
- É preciso manter pelo menos um **administrador com acesso total** ativo (com as três permissões de administração)
  cujas permissões não dependam do AD: uma conta local ou uma conta do AD
  com função atribuída manualmente. Alterações em usuários ou funções que eliminariam o último
  são recusadas.
- **Excluir** ou **desativar** um usuário cancela as reservas em andamento e
  futuras dele (as mesas voltam a ficar livres). A desativação também encerra imediatamente
  todas as sessões e invalida links pendentes de redefinição de senha; ao
  reativar a conta, é necessário um novo login. As mesas fixas continuam atribuídas.

## 3. Funções, permissões e grupos do AD

As permissões são concedidas por meio de **funções**:

| Permissão | Significado |
|--------------|-----------|
| Reservar mesas | Criar reservas para si mesmo |
| Reservar para outras pessoas | Criar reservas para usuários do AD e pessoas externas (só tem efeito junto com “Reservar mesas”) |
| Criar reservas em série | Reservar várias datas de uma só vez (só tem efeito junto com “Reservar mesas”). Inicialmente incluída em todas as funções |
| Ver a lista de presença | Só é relevante se a lista estiver restrita a funções autorizadas (seção 6) |
| Ver, enviar e votar em sugestões | Mostra a parte “Sugestões” na página Feedback. **Inicialmente não incluída em nenhuma função** |
| Gerenciar salas, mesas e o editor de plantas | Gerenciar corredores/áreas, salas e mesas; **além disso, ver todas as reservas com nomes** (mesmo que “Mostrar quem reservou cada mesa” esteja desativado) **e cancelá-las** |
| Gerenciar usuários, funções e mapeamentos de grupos do AD | Gerenciamento de usuários e permissões |
| Gerenciar configurações do sistema | Regras de reserva, LDAP, e-mail, parâmetros; além disso, relatos de erro e sugestões |

Estão predefinidas as funções **Administrador**, **Gestor de reservas** e **Usuário** (funções do sistema:
não podem ser excluídas nem renomeadas; suas permissões, exceto “Criar reservas em
série” e a de sugestões, só podem ser ampliadas, não retiradas – elas são referenciadas pelo nome, por exemplo, como função padrão para usuários do AD).
Você pode definir livremente suas próprias funções. Só pode renomear uma função quem tem
todas as permissões de administração contidas nela; a função atualmente definida como padrão para
usuários do AD não pode ser excluída nem renomeada (selecione antes outra função
padrão).

**Desativar reservas em série:** desmarque a caixa “Criar reservas em série” nas funções em questão;
isso também é possível nas funções do sistema. As permissões de várias funções se somam: quem
tiver a permissão por qualquer uma das funções pode reservar séries. As datas já reservadas são mantidas.

**Ativar as sugestões:** no início, as sugestões ficam desativadas, também após a atualização de uma versão anterior.
Marque “Ver, enviar e votar em sugestões” nas funções que devem usá-las. A função Administrador também precisa dela
para gerenciar as sugestões. Sem essa permissão, a página Feedback mostra apenas a parte para relatar erros. As
sugestões e os votos existentes são mantidos.

**Definir o idioma:** no formulário da função, é possível definir um idioma para todos os usuários da função. Ele vale
para a interface, os e-mails e a assinatura do calendário, e a seleção no perfil fica bloqueada. Quem já está conectado muda de idioma ao
abrir a próxima página. Com *Não definir*, vale a escolha feita no perfil ou, na falta dela, o padrão da
seção 6 (na configuração de fábrica, o idioma do navegador). Se várias funções de uma pessoa definirem idiomas diferentes,
vale o da primeira função em ordem alfabética. Antes do login, o idioma da função não pode ser aplicado.

**Configurações críticas de segurança somente para administradores com acesso total:** todas as configurações de LDAP e
Kerberos (inclusive o keytab), servidor de e-mail, porta, criptografia,
credenciais e certificado de cliente, a URL base e a segurança dos cookies só podem
ser **alteradas** por quem tem **todas** as permissões de administração – também na
importação de configurações. Caso contrário, quem as controlasse poderia obter acesso a qualquer conta
por meio de um servidor próprio de login ou de e-mail. O teste de conexão
LDAP e o e-mail de teste também estão disponíveis somente para administradores com
acesso total; as mensagens de erro indicam apenas o tipo de erro, e os detalhes ficam no
log do backend.

**Proteção contra escalonamento de privilégios:** você só pode conceder ou
retirar permissões de administração que você tem – isso vale para funções, atribuições de funções a
usuários, mapeamentos de grupos do AD e a função padrão. Contas com
permissões de administração que você não tem (ex.: um administrador com acesso total)
não podem ser editadas nem excluídas por você, e você também não pode redefinir a senha delas. Usuários
comuns e as permissões de reserva (“reservar”, “reservar para outras pessoas”) continuam podendo
ser gerenciados livremente. Assim, quem só tem “Gerenciar usuários, funções e mapeamentos de grupos do AD”
não consegue se tornar administrador com acesso total por conta própria.

**Grupos do AD → funções:** informe um grupo do AD (DN completo ou apenas o
nome do grupo/CN) e selecione a função. Os usuários do AD recebem as funções **mapeadas**
automaticamente a cada login, com base nos grupos a que pertencem –
inclusive com a retirada delas quando um grupo deixa de se aplicar. As funções atribuídas **manualmente** (em *Usuários*)
não são afetadas por essa sincronização e se mantêm após
novos logins – mesmo que a mesma função venha depois também de um grupo.
São consideradas somente as associações **diretas** (`memberOf`), sem
grupos aninhados e sem o grupo primário (geralmente “Usuários do domínio”).
Sem um mapeamento de grupo correspondente, vale a **função padrão** configurada (veja as
configurações de LDAP). Ela também é mantida quando você atribui manualmente outras
funções ao usuário. Se não quiser isso, remova-a no cadastro do usuário: enquanto ele tiver
outra função, ela não volta no login.

## 3a. Unidades e andares

Em *Unidades*, você representa a estrutura dos prédios: as **unidades** (com endereço
opcional, nome padrão “Unidade”) contêm **andares** (nome livre, nome padrão
“Andar”, único em cada unidade). A ordem é alterada com os botões de seta. A atribuição de um
corredor a um andar e sua posição na ordem são definidas em *Áreas*; a
página de reservas ordena as áreas da mesma forma (unidade · andar – corredor).

Para cada unidade, também é possível definir:
- **País** e **Região**: determinam quais feriados oficiais aparecem ao reservar. Sem
  essa informação, vale a seleção feita em *Reservas e sistema*. Feriados municipais e os que valem apenas em partes
  de uma região podem faltar; se necessário, cadastre-os como feriados próprios.
- **Fuso horário**: é sugerido de acordo com o país; em países com vários fusos horários, confira
  a sugestão. Sem essa informação, vale o fuso horário da instalação (`TIMEZONE`, veja o manual de operação).

As reservas sempre valem no **horário local da unidade** e não são convertidas para ninguém. Também
“hoje”, a antecedência máxima das reservas, os e-mails de lembrete e o esvaziamento diário da lista de presença seguem
esse horário. Se você alterar o fuso horário ou atribuir uma área a outra unidade, as reservas
existentes mantêm seus horários: 8:00 continua sendo 8:00. A faixa de horário reservável (ex.: das 6:00 às
20:00) é a mesma para todas as unidades.

## 4. Corredores/áreas e editor gráfico

Em **Áreas**, você gerencia as áreas reserváveis (normalmente, um **corredor** com salas):
nome, identificador (sigla), descrição, atribuição a unidade/andar, ativa/inativa.
“Editor gráfico” abre a planta.

### 4.1 Princípio básico

- A **desativação** de uma área com reservas em andamento ou futuras precisa ser
  confirmada; as reservas são canceladas.
- Uma área mostra no centro um **corredor**; nas laterais ficam as **salas**.
  O corredor pode **fazer curvas em ângulo**, e não é preciso haver salas em toda a sua extensão.
- **Escala:** 1 m = 100 px. O editor oferece uma **área de desenho livre**: você pode desenhar em
  **todas as direções**; a área exibida cresce e diminui automaticamente
  conforme o conteúdo.
- As **mesas** só podem ser posicionadas **dentro de salas**; mesas,
  armários e escaninhos **não podem se sobrepor** – posições inválidas são marcadas em
  vermelho e desfeitas ao soltar; a verificação também é feita ao salvar.
  O que conta é o **centro** da mesa; se a mesa atravessar uma parede, ela é
  **marcada em laranja** (apenas um aviso). Se uma sala for remodelada ou
  reduzida, suas mesas permanecem no lugar; se depois disso uma delas não estiver mais em nenhuma sala,
  ela fica **marcada em vermelho** até ser movida ou até que a sala seja ajustada.
- **Tamanho:** incluindo a margem, uma planta pode ter no máximo **200 m × 200 m**;
  o editor avisa ao salvar se os objetos estiverem mais afastados do que isso.

### 4.2 Objetos

Pela barra de ferramentas, você adiciona: **Sala, Mesa, Mesa de reunião,
Trecho de corredor, Parede, Porta, Janela, Armário, Armário de escaninhos, Armário de material de escritório, Copiadora,
Servidor, Escada, Elevador, Extintor de incêndio, Desfibrilador (DEA), Kit de primeiros socorros, Bebedouro,
Copa, Cafeteira, Geladeira, Lava-louças, Banheiro feminino, Banheiro masculino,
Banheiro acessível, Chuveiro, Rota de fuga à esquerda/à direita (placas verdes de emergência, dica ao passar o mouse
ativada por padrão), Sistema de videoconferência, Pebolim, Fragmentadora de papel, Rótulo**
(o menu de contexto “Adicionar aqui” no editor lista os mesmos objetos em ordem alfabética).
Os objetos de copa podem ser posicionados livremente (ex.: a cafeteira sobre a
bancada da copa); a fragmentadora de papel, assim como os armários, passa pela verificação de sobreposição.
Os trechos de corredor são sempre exibidos abaixo de todos os outros objetos.
Para cada objeto, é possível definir uma **Cor** – exceto para as placas
padronizadas (extintor de incêndio, desfibrilador, kit de primeiros socorros, rota de fuga à esquerda/à direita,
banheiro feminino/masculino/acessível); as dimensões padrão de novos
objetos são definidas no item de menu *Objetos*.

A paleta é dividida em grupos que você pode abrir e fechar; o navegador se lembra disso. Ela também contém mais **placas
de segurança** (Alarme de incêndio, Mangueira de incêndio, Ponto de encontro, Telefone de emergência, Lava-olhos, Chuveiro
de emergência) e **pictogramas** (Recepção, Cabideiro, Cabine telefônica, Sala de descanso, Refeitório, Biblioteca,
Sala de correspondência, Quadro de avisos, Máquina de lanches, Máquina de bebidas, Planta, Lixeira, Recicláveis, Banheiro
unissex, Bicicletário, Estacionamento, Estação de recarga). A cor deles não pode ser alterada; eles são posicionados
livremente e aparecem na legenda da planta de reservas assim que a área os contém. Se faltar algo, crie **objetos
próprios** ([seção 4a](#4a-objetos-dimensões-e-dica-ao-passar-o-mouse)).

- **Mesas de reunião**: com “Reservável (ativa)”, você define se elas podem ser reservadas.
- **Salas**: para cada sala, informe um **Número da sala** (aparece na planta e na
  lista de mesas da página de reservas). Os números pertencem às salas – corredores/áreas
  recebem em *Áreas* apenas um **Identificador** (sigla). A propriedade
  **“Projetor disponível”** é exibida na planta (símbolo de projetor). Com **“Mostrar metragem da sala
  (m²)”**, você define para cada sala se a metragem calculada a partir das medidas das paredes aparece
  na planta (padrão: ativado).
- **Mesas fixas**: nas propriedades da mesa, informe em **“Mesa fixa
  de”** um nome de usuário (local ou do AD, com sugestões de busca). A mesa fica então
  atribuída permanentemente e excluída da reserva livre; campo vazio = mesa compartilhada.
- **Excluir mesa**: ao salvar, as mesas removidas são **excluídas com todas as suas
  reservas**. Se houver reservas para hoje ou futuras, aparece antes uma
  **mensagem de aviso**, que você precisa confirmar expressamente.

### 4.3 Uso do editor

- **Inserir:** adicione novos objetos pela **barra de ferramentas** ou
  **clicando com o botão direito na área de desenho** (menu de contexto) – com o botão direito,
  o objeto é criado **no local do clique** (as regras de posicionamento são verificadas).
  Ao inserir pela barra de ferramentas, a página rola automaticamente até a
  área de desenho e a visualização é centralizada no novo objeto (o nível de zoom
  é mantido).
- **Seleção múltipla:** **Ctrl+clique** (macOS: Cmd; como alternativa, **Shift+clique**)
  seleciona vários objetos (clicar de novo = desmarcar).
  A seleção é movida em conjunto (arrastando com o mouse um objeto da seleção ou com as
  teclas de seta) e excluída em conjunto com **Del** (com confirmação); nesse caso, as propriedades
  ficam desabilitadas. O **retângulo de seleção** é mais rápido: **Shift + arrastar** em uma área livre
  adiciona à seleção todos os objetos dentro do retângulo – móveis, quando o centro deles está dentro; salas, corredores
  e paredes, somente quando estão inteiramente dentro.
- **Alinhar ao arrastar:** os móveis se encaixam nas bordas e nos centros dos móveis vizinhos, bem como nas paredes e no
  centro da sala em que estão; **linhas-guia** coloridas mostram a referência. O cálculo usa a rotação do objeto
  arrastado: em uma sala inclinada, “mesma altura” significa paralelo às paredes dela. Em vizinhos com outra
  rotação, só há encaixe pelo centro. **Shift** desativa o encaixe.
- **Alinhar seleção:** selecione dois ou mais móveis e clique em uma borda ou em um centro em **Alinhar**.
  O móvel com **contorno contínuo** é a referência e não se move; inicialmente, é o último selecionado;
  clicar em outro móvel da seleção faz dele a referência. Salas, corredores, paredes, portas e janelas na seleção não são afetados. Esquerda, direita, em cima e embaixo valem como você vê na tela, mesmo com a visualização
  girada. **Espaço ↔/↕** distribui os intervalos por igual a partir de três objetos. **Igualar
  rotação** adota a rotação do objeto de referência ou, com um único objeto, a da parede mais próxima, sempre pelo
  caminho mais curto – mesas frente a frente, portanto, continuam frente a frente. Se objetos fossem ficar
  sobrepostos ou mesas fora de uma sala, nada é alterado.
- **Duplicar e copiar:** **“Duplicar”** (Ctrl+D) coloca uma cópia da seleção no
  espaço livre mais próximo, de preferência logo à direita; **“Copiar”** (Ctrl+C) e
  **“Colar”** (Ctrl+V) fazem o mesmo em duas etapas. Com o **botão direito → “Colar cópia
  aqui”**, você mesmo define o local. Uma **sala** é copiada com mesas,
  móveis, portas e janelas e compartilha a parede com a original. Em seguida, a
  cópia fica inteiramente selecionada e pode ser movida em conjunto. As mesas
  recebem novos nomes; **números de sala e atribuições fixas** devem ser definidos novamente.
- **Girar seleção:** informe o ângulo em graus e clique em **↺/↻** ao lado. As salas giram
  com todo o conteúdo; uma seleção múltipla gira como um todo em torno do seu centro. Se mesas fossem
  ficar fora de uma sala ou sobrepostas, a rotação é recusada.
- **Mover:** clique no objeto e arraste; uma sala leva consigo mesas, móveis, portas
  e janelas (grade global de 1 cm – assim, elementos
  girados também se encaixam com precisão). **Paredes, trechos de corredor e salas** se encaixam
  magneticamente uns nos outros ao serem movidos (de preferência canto com canto;
  junções em T são possíveis): sala com sala de modo que os **traços das paredes se sobreponham, formando uma
  parede comum**; corredores e salas terminam nas paredes pela
  **borda externa visível**. **Portas e janelas** se acoplam, ao
  soltar, à parede mais próxima: adotam a **espessura da parede**, alinham-se
  em paralelo e ficam exatamente sobre ela; a posição ao longo da parede
  é mantida. **Tecla Shift = ímã desligado:** enquanto Shift estiver pressionada ao
  arrastar, nada se encaixa magneticamente (só permanece a grade de 1 cm) – assim,
  é possível posicionar elementos propositalmente bem ao lado de um ponto de encaixe. Depois
  de soltar a tecla, o ímã volta a funcionar no próximo arraste;
  Shift+clique sem movimento continua marcando/desmarcando para a seleção múltipla.
- **Editar propriedades:** os rótulos (nome, texto, número da sala) são aplicados
  **imediatamente ao digitar**; todos os outros campos, no máximo ao sair
  do campo ou ao clicar em outro objeto – nenhuma entrada se perde.
- **Objeto Rótulo:** texto livre na planta com **Tamanho da fonte**,
  **Negrito**, **Itálico** e **cor da fonte** ajustáveis (painel de propriedades). Os valores padrão
  são definidos em **Administração → Objetos**, diretamente na linha “Rótulo”.
- **Videoconferência:** as salas podem ser identificadas com a caixa de seleção **“Videoconferência disponível”**
  (padrão: desmarcada); na planta, aparece um símbolo de câmera
  no canto superior direito da sala.
- **Estilo do texto das salas:** para os três textos de uma sala (**Rótulo,
  Número da sala, Metragem**), é possível ajustar, em cada sala, tamanho da fonte, cor da fonte, negrito e itálico
  (seção “Estilo do texto” nas propriedades da sala). Valores padrão:
  **Administração → Objetos**, linha “Sala”. Ali também é possível aplicar o
  estilo de texto padrão salvo a **todas as salas de uma área**
  (selecione a área e confirme a pergunta de segurança; tem efeito sobre o
  layout publicado e sobre um rascunho salvo).
- **Rótulos de objetos:** armários de material de escritório e escaninhos só mostram o rótulo
  se um texto tiver sido informado. O rótulo tem uma **alça amarela** para
  movê-lo livremente e, ao lado, uma **alça de rotação** (passos de 15°; com
  Shift/Ctrl, de grau em grau);
  ao mover o objeto, o rótulo o acompanha.
- **Tamanho das paredes:** as paredes têm **duas alças separadas** – na **ponta da parede**,
  para o **comprimento** (puxa ao longo da parede), e no **lado longo**, para a
  **largura/espessura** (puxa perpendicularmente a ela). Os valores exatos ficam, como de costume,
  nas propriedades (comprimento/profundidade em metros).
- **Girar:** durante a rotação, uma pequena indicação ao lado do
  ponteiro do mouse mostra o **ângulo atual em graus** (desaparece ao soltar).
  Todo objeto que pode ser girado tem uma **alça de rotação** (círculo acima);
  arrastá-la gira em **passos de 15°**; com a **tecla Shift ou Ctrl** pressionada,
  a rotação é feita **de grau em grau**.
- **Redimensionar:** alça no canto do objeto (também para armários, escaninhos etc.).
  Com a **tecla Shift** pressionada, as **proporções**
  são mantidas – o eixo mais arrastado comanda e o outro acompanha.
- **Paredes das salas:** com uma sala selecionada, aparecem **alças de borda em todas as paredes**
  (também em salas poligonais): arrastar desloca a parede inteira perpendicularmente (altera o tamanho por
  aquela borda), com encaixe em salas vizinhas, paredes e corredores (Shift = ímã desligado). Um **clique sem arrastar** seleciona a parede (com destaque) e abre
  um **pequeno campo junto à própria parede**, no qual você informa o comprimento em metros –
  ele desaparece ao desmarcar. Todos os comprimentos também constam nas propriedades.
  Ao alterar um comprimento, só a **parede vizinha se desloca em paralelo**; todos os ângulos são
  mantidos (um retângulo continua retângulo, e uma sala em L continua com ângulos retos). Se a forma
  não for possível com esse comprimento, o editor avisa e não altera nada.
- **Rótulo da sala:** nome, número da sala e indicação de m² giram com a sala e
  podem ser **movidos livremente** pela alça amarela. Sem posição própria, o
  bloco fica no centro da parte superior em salas retangulares; nas demais, fica centralizado **dentro** da sala – também em formas de L, U e
  T. Em salas estreitas, o bloco fica na vertical ou menor. Os símbolos de projetor e videoconferência ficam no canto superior direito da sala;
  em formas livres, no canto mais próximo em que couberem.
- **Alças:** em visualizações muito reduzidas de plantas grandes, as alças mantêm um
  tamanho mínimo utilizável; para trabalhos finos em objetos pequenos, amplie a visualização.
- **Cantos da sala (trapézio):** além disso, toda sala tem **alças de canto** (verdes). Arrastar um
  canto molda a sala livremente – inclusive em **forma de trapézio**. As paredes não podem se
  cruzar: uma forma assim é marcada em vermelho e desfeita ao soltar. Os cantos se encaixam em **ângulos de 90°**
  (em relação aos cantos vizinhos), em paredes de outras salas e em bordas de corredores. Ao arrastar
  um canto pela primeira vez, um retângulo se transforma automaticamente em forma livre; com **“Converter em
  retângulo”** (propriedades), você volta ao retângulo. A indicação de m² e a
  regra “mesas somente dentro de salas” consideram a forma real.
- **Fixar o ângulo de um canto:** quando o ponteiro do mouse se **aproxima de uma alça de canto**,
  abre-se automaticamente uma **pequena janela de ângulo** com o
  **ângulo interno** atual do canto. Informe ali um **ângulo fixo** (1–359°):
  a parede que sai do canto gira rigidamente em torno dele com todos os cantos seguintes
  (todos os comprimentos de parede são mantidos), e a parede de fechamento compensa a diferença. Os ângulos
  fixos também são mantidos ao **arrastar outros cantos ou paredes**,
  são **salvos com o layout** e marcados em **violeta** na alça do
  canto. Se não for possível respeitar vários ângulos fixos ao mesmo tempo, a alteração é
  recusada; ao remover um canto, os ângulos fixos dos cantos vizinhos são descartados. Com **“Automático”**, você desfaz a fixação – o canto
  volta a poder ser arrastado livremente.
- **Trechos de corredor:** um corredor é formado por **trechos de corredor independentes** (quadriláteros
  livres). Cada trecho pode ser **excluído (Del), acoplado e
  desacoplado individualmente** e tem **largura própria**. As **alças dos cantos** moldam o trecho livremente –
  inclusive em **forma de trapézio**; os cantos se encaixam **magneticamente e com exatidão** nos cantos de outros
  trechos (acoplamento contínuo), bem como **rentes a pontas de paredes, linhas de paredes e
  paredes de salas** – assim, os corredores terminam nas paredes sem desnível.
  As **alças das bordas** movem – como nas
  salas – **cada lado separadamente**; assim, você altera a largura de um só lado, em vez de
  simetricamente. A borda deslocada também se encaixa: ela passa **exatamente por
  cantos próximos de salas e paredes** ou fica **rente à borda externa de paredes**
  (o raio de captura se adapta ao zoom).
  A **alça de rotação** (círculo dentro do trecho ou, em trechos estreitos, acima dele) **gira** o trecho inteiro
  em torno do seu centro (passos de 15°; com Shift/Ctrl, de grau em grau). Larguras exatas são informadas em metros nas
  propriedades.
  **“Adicionar trecho de corredor (início/fim)”** cria um novo trecho, separável, na
  borda final compartilhada; **“Ramificar a partir do canto selecionado”** (clique antes em um canto) cria
  uma ramificação perpendicular e rente. **“Acoplar ao trecho de corredor
  mais próximo”** encosta a borda voltada para o trecho mais próximo rente a ele;
  **“Desacoplar (soltar)”** desloca o trecho para que possa ser movido livremente.
  Trechos acoplados compartilham a borda e se unem **sem recorte nem
  sobreposição**. Corredores existentes de versões anteriores são divididos automaticamente
  em trechos individuais ao abrir o editor (as junções permanecem contínuas).
- **Navegação:** **roda do mouse** = zoom (em torno do ponteiro); mova a visualização com o
  **botão do meio do mouse** ou – em uma área livre – com o **botão esquerdo do mouse pressionado**
  (ali, o ponteiro vira uma mão); botões +/−/“Ajustar à tela”.
- Os **corredores** formam um **ângulo** nos seus vértices e vão até a
  parede no canto (sem arco).
- **Dica ao passar o mouse por objeto:** nas propriedades do objeto, em
  **“Dica ao passar o mouse na planta de reservas”**, escolha entre *Padrão* (conforme o item de menu “Objetos”),
  *Mostrar* e *Não mostrar*.
- **Excluir:** remova o objeto selecionado com a **tecla Del** ou com o botão.
- **Desfazer:** **Ctrl+Z** ou botão “↶ Desfazer” (até 60 passos).
- **Teclado:** os objetos selecionados podem ser movidos com as teclas de seta em **0,1 m**
  e, com **Shift, em 0,01 m** (ajuste fino); todos os valores também podem ser editados
  como números.
  **Tab** percorre os objetos da planta, **Enter** seleciona (vários com **Ctrl**), Enter novamente leva às
  propriedades e **Esc** volta ao objeto; na planta, Esc desfaz a seleção. Os botões de seta na planta também movem o
  enquadramento.
- **Sem mouse:** em **Cantos**, nas propriedades de uma sala, você define a posição e o ângulo de cada canto
  (“Automático” libera um ângulo fixo), insere cantos e os remove. A **posição do rótulo** e o **canto para a
  ramificação** de um trecho de corredor também são campos.
- **Girar visualização** (apenas a exibição; os rótulos continuam legíveis): os botões **↺/↻** giram a visualização em
  passos de 15°; o ângulo também pode ser **digitado livremente como número** (“Redefinir”
  volta a 0°). Com a visualização girada, **novos objetos são inseridos de acordo com o ângulo de
  rotação**, o **zoom funciona corretamente no ponteiro do mouse** e o **movimento com
  as teclas de seta segue a direção da tela** – assim, partes do prédio que na realidade são
  inclinadas podem ser desenhadas fielmente. As **alças dos cantos** de uma sala ou de um trecho de corredor desenhado na
  visualização girada se encaixam na
  **horizontal/vertical da tela** dos cantos vizinhos (ângulos retos como em 0°).
  “Redefinir” gira de volta em torno do centro da imagem – o ponto em edição continua visível;
  **salvar e publicar** não alteram rotação, zoom nem enquadramento.
- **Escada:** o objeto mostra uma **seta de direção centralizada** (sem o
  rótulo “Escada”). Na propriedade **Direção da escada**, escolha
  **Subir ↑** ou **Descer ↓**.
- **Cantos da sala:** **clicar com o botão direito em uma parede da sala** insere ali um novo
  **canto** (também são possíveis salas em L, que “dobram a esquina”); **clicar com o botão direito em
  uma alça de canto** remove o canto (mínimo de três cantos). As salas são sempre
  fechadas – não surgem trechos de parede abertos; a indicação de m² acompanha a
  forma real.
- **Trechos de parede:** nas propriedades da sala, o **comprimento de cada
  trecho de parede** é definido individualmente em metros (em vez de comprimento/largura); a última
  parede fecha a sala e resulta das demais.
- **Tamanho e posição:** alterar o tamanho **não desloca nem mesmo objetos girados** –
  o canto superior esquerdo (na direção do objeto) permanece como âncora.
- **Ações (rascunho e publicação):** logo acima da área de desenho estão
  **“↶ Desfazer”**, **“Salvar rascunho”** (guarda o estado como rascunho – ainda não visível em
  “Reservar”), **“Publicar rascunho”** (torna o estado disponível para
  todos os usuários; ao excluir mesas com reservas, o aviso continua aparecendo),
  **“Restaurar última versão publicada”** (descarta o rascunho e as edições atuais e
  restaura a última versão publicada) e **“Descartar e voltar
  à lista de áreas”**. Se, nesse meio-tempo,
  outra pessoa tiver salvado a mesma área, o editor pergunta antes de substituir. Um rascunho salvo é carregado
  automaticamente na próxima vez que o editor for aberto (com aviso).

### 4.4 Mesas

Para cada mesa, você define nome, se ela é reservável, cor, atribuição fixa, se houver, e os
**parâmetros de equipamento** (ex.: Número de monitores, Altura regulável). Os monitores e o
símbolo ↕ (altura regulável) são exibidos diretamente na mesa. Para excluir
mesas com reservas, veja “Excluir mesa” acima (mensagem de aviso com confirmação).

Se uma mesa for definida como **não reservável**, suas reservas futuras são canceladas ao
publicar; se ela for **atribuída de forma fixa** a uma pessoa, são canceladas as
reservas futuras de **outras** pessoas nessa mesa. O editor
informa o número de reservas canceladas após a publicação.

### 4.5 Exportar / importar

Em *Áreas*, você exporta toda a configuração das salas (áreas, plantas,
mesas, parâmetros), com endereço, país, região e fuso horário das unidades, como **JSON** e a importa
novamente. A importação cria com esses dados as unidades que faltam, inclusive as que não têm áreas; as existentes permanecem inalteradas; se o
país ou o fuso horário de uma unidade existente for diferente, aparece um aviso. A importação atualiza
as áreas pelo identificador e as mesas pelo nome; arquivos de exportação mais antigos
(versão 1) são aceitos automaticamente. Nomes de mesa duplicados dentro de uma área e
cores inválidas são recusados com uma mensagem de erro; mesas desativadas pela
importação perdem suas reservas futuras. Se uma área inteira estiver desativada
no arquivo, suas reservas futuras são canceladas e contadas nos avisos.

- **Equipamentos:** os parâmetros que o arquivo conhece, mas deixa sem valor, são removidos na importação. Assim, um
  backup restaura o estado daquele momento.
- **Mesas fixas:** se o sistema não conhecer uma pessoa atribuída (nem no
  AD) ou se a conta dela estiver desativada, toda a importação é recusada, com indicação
  do nome. Crie a conta ou remova `assigned_username` do arquivo.
- **Posicionamento:** mesas fora de uma sala e sobreposições são importadas, mas
  informadas como avisos. O editor só volta a salvar a área quando elas forem corrigidas.
- **Objetos próprios:** o arquivo contém seus tipos de objeto próprios com as imagens. A importação cria os que faltam; os
  existentes não mudam e, se forem diferentes, aparece um aviso. Basta a permissão para salas.

## 4a. Objetos (dimensões e dica ao passar o mouse)

No item de menu **Objetos** (antes “Dimensões dos objetos”), você define dois padrões para cada tipo
de objeto: o **comportamento padrão da dica ao passar o mouse** na planta de reservas
(caixa de seleção “Dica ao passar o mouse na planta de reservas”; ativada por padrão para elevador, extintor de incêndio,
desfibrilador, kit de primeiros socorros, copiadora, servidor, armário de escaninhos, bebedouro,
copa, cafeteira, geladeira, lava-louças, banheiro feminino/masculino/acessível,
chuveiro, rota de fuga à esquerda/à direita, sistema de videoconferência, pebolim, fragmentadora de papel e todas as outras placas de segurança e pictogramas – as mesas
sempre mostram suas reservas) e as dimensões padrão
(comprimento × largura/profundidade em centímetros) de **todos** os objetos que podem ser inseridos no editor –
da sala aos ícones de segurança, passando por mesas e armários. Ao inserir
um objeto no editor gráfico, essas dimensões são aplicadas inicialmente; os objetos
existentes não mudam. Com “Restaurar valores padrão”, você recupera os
valores de fábrica (salve em seguida).

### Objetos próprios

Na mesma página, em **Objetos próprios**, você cria outros tipos de objeto, por exemplo uma mesa de pingue-pongue ou o
mascote da empresa. É necessária a permissão para configurações. Para cada tipo, você informa:

- **Nome:** aparece no editor, na dica ao passar o mouse e na legenda (nesta, só os tipos com imagem). Ele não é traduzido e deve ser único.
- **Medidas** e **dica ao passar o mouse na planta de reservas**, como nos objetos incluídos.
- **Mobiliário:** se marcado, o objeto não pode sobrepor mesas nem outro mobiliário (como um armário).
- **Imagem** (opcional): PNG, JPEG, GIF, WebP ou SVG de até 5 MB e 16 megapixels. Vistas superiores e pictogramas simples com fundo
  transparente funcionam bem. Sem imagem, aparece uma área da **cor** escolhida com o nome.

No editor, esses tipos ficam em “Objetos próprios” e podem ser movidos, girados e redimensionados como todos os outros.
O nome, a imagem, a dica e “Mobiliário” valem imediatamente em todas as plantas; as medidas e a cor, só para objetos
inseridos depois. Se já houver uma sobreposição ao ativar “Mobiliário”, ela aparece em vermelho no editor, e a área só pode
ser salva novamente depois de corrigida. Um tipo só
pode ser excluído quando nenhuma planta e nenhum rascunho o contém; a mensagem informa as áreas afetadas.
São possíveis no máximo 200 tipos; suas imagens convertidas podem ocupar no total até 8 MB.

O servidor recria as imagens enviadas a partir de seus pixels; todo o resto do arquivo é descartado. Se houver um
antivírus configurado (manual de operação), ele verifica cada arquivo antes. Use somente imagens cujos direitos
necessários você possui.

## 4b. Reservas (todas as pessoas)

Em **Reservas**, você vê **todas as reservas de todas as pessoas** em um
**intervalo de datas** ajustável – com mesa, sala, área, “Reservada para/por” e status.
Ali você pode **cancelar** reservas em andamento e futuras (com confirmação; depois ficam identificadas como
“cancelada”); as encerradas não podem mais ser alteradas.

**Retenção:** as reservas são **excluídas definitivamente de forma automática 30 dias após o
término** (tarefa noturna em segundo plano e também na inicialização do backend). A mesma execução remove sessões expiradas,
links expirados de redefinição de senha e registros antigos do bloqueio de login. Por isso, a visão geral
alcança no máximo 30 dias no passado.

**Ocupação:** abaixo, consta para cada área o percentual das mesas de livre reserva que está reservado: na
média, por dia da semana e no dia de maior ocupação. São contados os dias de segunda a sexta-feira, exceto os feriados da unidade;
mesas fixas e mesas desativadas ficam de fora. Uma mesa conta como reservada mesmo que esteja ocupada apenas
por algumas horas. A base é o conjunto atual de mesas. A análise não contém pessoas;
ainda assim, em áreas com apenas uma ou duas mesas, é possível tirar conclusões sobre indivíduos.

### Observação sobre envio de arquivos (PEM, keytab)

Se o navegador for executado em uma sandbox (Snap/Flatpak, ex.: Firefox no Ubuntu),
ele não poderá ler arquivos de algumas pastas. Nesse caso, aparece uma
mensagem de erro no envio – copie o arquivo para a sua **pasta
pessoal** e selecione-o novamente.

## 5. Catálogo de parâmetros

O catálogo de parâmetros é gerenciado em **Objetos**, diretamente no objeto
**Mesa** (o botão “Parâmetros…” abre o catálogo):
características de equipamento com nome, âmbito de aplicação
(mesa/sala/ambos) e tipo de dado (número, sim/não, texto). É possível adicionar
e excluir parâmetros; os valores são definidos no editor. A **lista de
mesas** da página de reservas também filtra pelas características “Número de
monitores”, “Dock station” e “Altura regulável”.

## 6. Configurações de reservas e do sistema

- **Nome do aplicativo:** deixe vazio para usar o nome predefinido no idioma de cada pessoa (“Reserva de Mesas”, em inglês
  “Shared Desk Booking” etc.). Um nome próprio vale em todos os idiomas.
- **Logotipo:** envie um arquivo de imagem (PNG, JPEG, GIF, WebP ou SVG de até 5 MB e 16 megapixels) e mostre-o à esquerda, antes do nome,
  ou no canto superior direito. Ele também aparece na página de login. O envio tem efeito imediato; a posição e o texto
  alternativo, ao clicar em “Salvar configurações”. As imagens são tratadas como descrito na [seção 4a](#4a-objetos-dimensões-e-dica-ao-passar-o-mouse).
- **Aviso legal e política de privacidade:** para cada um, *Não mostrar*, *Link para outro site* ou *Texto digitado aqui*
  (por idioma). Ambos aparecem no rodapé de todas as páginas, inclusive antes do login. Linhas em branco separam
  parágrafos; `## Título`, `- item` e `[texto](https://…)` formatam o texto. Se faltar um idioma, aparece o texto do idioma
  padrão; senão, o alemão ou outro existente. O aplicativo não verifica o conteúdo.
- **Antecedência máxima das reservas** (dias; padrão de 28 dias = 4 semanas, no máximo 365),
  **reservas de dia inteiro/por hora** (pelo menos uma das opções precisa estar ativa) e a faixa de horário das reservas (a partir de/até, em horas).
- **Limites diários** (em ambos, **0 = sem limite**, no máximo 100): **reservas próprias** por pessoa
  e dia (padrão: **1**) e **reservas para outras pessoas** – internas e
  externas somadas – por pessoa que reserva e por dia (padrão: **6**). Acima do
  limite, o sistema recusa a reserva com uma mensagem; reservas
  canceladas não são contadas.
- **Mostrar quem reservou cada mesa** (ativado/desativado) e **visualização do histórico** (ativada/desativada).
- **Lista de presença:** *Visível para todos os usuários conectados* (padrão), *Visível somente para funções
  autorizadas* ou *Desativada*. Na opção intermediária, só veem a lista as funções com a permissão
  “Ver a lista de presença”; todos podem registrar a própria presença, e a página inicial informa
  a eles quais são as funções autorizadas. Ao desativar a lista ou ampliá-la para todos, os registros
  existentes e a exibição automática nas reservas são excluídos. Se somente os gestores virem a
  lista, ela pode facilmente parecer uma forma de controle – em caso de dúvida, consulte antes os responsáveis pela proteção de dados e a
  representação dos funcionários.
- **Assinatura do calendário com as próprias reservas** (padrão: ativada): cada pessoa pode gerar no perfil um link
  secreto pelo qual programas de calendário acessam suas reservas sem login. É armazenado apenas um hash
  do link. Desativar a opção bloqueia todos os links imediatamente; ao reativá-la, eles voltam a valer. Um link deixa de valer quando a pessoa o
  substitui ou exclui, quando sua senha é alterada ou quando a conta é desativada aqui. **Se uma conta for bloqueada somente
  no AD, o link continua válido** – nesse caso, desative-a também no gerenciamento de usuários.
- **Feriados:** o **País** definido aqui vale para todas as unidades sem país próprio. Para a Alemanha, todos os
  feriados oficiais estão disponíveis para seleção, e os de âmbito nacional vêm pré-selecionados; para outros países,
  você seleciona apenas a região. A escolha de um **estado** alemão marca as caixas correspondentes; depois,
  cada feriado pode ser alterado individualmente. Os feriados que só valem em
  partes de um estado são indicados na página para que você os marque manualmente. Eles aparecem ao reservar como
  aviso e não bloqueiam nenhuma reserva. Em **Feriados próprios e dias de folga**, é possível
  cadastrar outros dias ou períodos com nome próprio, se desejado com repetição anual –
  por exemplo, férias coletivas. Eles valem em todas as unidades; indique o local no nome se apenas uma
  delas for afetada.
- **Idioma** (cartão “Geral”): *Conforme o navegador*, *Deutsch*, *English*,
  *Français*, *Español*, *Italiano* ou *Português (Brasil)*. Vale para todos que
  não escolheram um idioma no próprio perfil e cuja função não define um (seção 3), bem como para os e-mails enviados a eles (com *Conforme o
  navegador*, os e-mails são em alemão). Navegadores já abertos de outras pessoas adotam uma
  alteração após a saída do sistema ou na próxima inicialização do navegador. Funções e características predefinidas aparecem traduzidas; nomes
  definidos por você, salas e feriados próprios permanecem como foram digitados.
- **Segurança dos cookies** (flag Secure) para operação com HTTPS.
- **Exportar/importar configurações**: salvar todas as configurações em um arquivo JSON
  e importá-las novamente (sem o logotipo e, por segurança, sem as senhas).

## 6a. Contas de usuário: senhas

- Ao criar/editar contas locais, você pode cadastrar um **endereço de e-mail**
  (para lembretes e para a função de senha esquecida).
- Ao definir uma senha, você pode marcar que ela **deve ser alterada no próximo
  login** (pré-selecionado ao criar a conta) – nesse caso, o usuário é direcionado à página de perfil até fazer a alteração.
- **Senha esquecida:** o link de redefinição no e-mail é formado a partir da **URL base** do
  aplicativo (configuração `app.base_url`, ex.: `https://buchung.firma.de`;
  como alternativa, definida pela equipe técnica em `PUBLIC_BASE_URL`). Se nenhuma
  URL base estiver configurada, **nenhum** e-mail de redefinição é enviado. Para cada entrada
  (nome de usuário ou endereço de e-mail), são processadas no máximo 5 solicitações em 15 minutos
  (20 por endereço IP); o login da
  conta não é afetado. Após uma redefinição ou
  alteração de senha, todas as outras sessões da conta são encerradas e os
  links de redefinição ainda pendentes perdem a validade.

## 6b. Relatos de erro

Em *Relatos de erro*, você vê todos os relatos dos usuários com descrição,
passos para reproduzir e capturas de tela anexadas. Além disso, em cada
relato você pode **adicionar comentários** (histórico com data, hora e autor) – a pessoa que fez o
relato vê essas respostas em Feedback → “Meus relatos”. O **Status**
é alterado em cada relato: **novo → em andamento → corrigido**. As sugestões são gerenciadas diretamente na
página *Feedback* (marcar como implementada ou excluir), desde que a sua função inclua a permissão para sugestões.

## 7. LDAP / Active Directory e SSO

Em *LDAP e SSO*, você configura a integração com o AD inteiramente pela interface:

- Servidor, porta, LDAPS/StartTLS, verificação do certificado, DN de bind e senha de bind
  (conta de serviço), DN base e filtro de usuários. O **valor padrão do
  filtro de usuários** aceita **UPN ou sAMAccountName** como nome de login:
  `(&(objectClass=user)(!(objectClass=computer))(!(userAccountControl:1.2.840.113556.1.4.803:=2))(|(userPrincipalName={username})(sAMAccountName={username})))` –
  assim, a resolução do principal do Kerberos (nome curto) após o SSO também funciona.
  Se um nome corresponder a **várias** contas, o login é recusado.
- **Contas desativadas e contas de computador** são recusadas independentemente do filtro e
  não aparecem na busca de pessoas. Uma **sessão já aberta**, porém, continua por até **12 horas** após a
  desativação no AD. Se o acesso precisar terminar imediatamente,
  desative também a conta em *Usuários*.
- **Mapeamento de atributos**: os nomes dos atributos para **UUID/GUID, UPN, nome de exibição,
  nome, sobrenome e endereço de e-mail** podem ser configurados livremente (padrão:
  objectGUID, userPrincipalName, displayName, givenName, sn, mail). A **identificação
  única** de um usuário é feita pelo **UUID/GUID** – assim, uma conta é reconhecida
  corretamente mesmo depois de renomeada; o **UPN** serve como nome de login.
  O nome e o endereço de e-mail são obtidos do AD a cada login; um endereço
  **excluído** lá também é removido aqui (inclusive os adicionados manualmente).
- **“Testar conexão”** verifica imediatamente os dados atuais (mesmo não salvos).
- **AD indisponível:** o login informa isso expressamente e não conta como
  tentativa sem sucesso. As **contas locais** (ex.: `admin`) continuam podendo entrar.
- **Desativar o LDAP** só é possível se houver um administrador com acesso total ativo que tenha uma
  conta **local**; caso contrário, ninguém mais teria acesso à administração.
- **Autoridade certificadora interna:** veja o manual de operação, seção 3.4. A
  verificação do certificado não deve ser desativada por esse motivo.
- Função padrão para usuários do AD sem mapeamento de grupo (precisa existir; informe as funções predefinidas
  pelo nome em alemão também nos outros idiomas, ex.: `Benutzer`).
- **SSO Kerberos:** ative-o, informe o service principal e envie o **arquivo
  keytab**. Um arquivo ilegível é recusado (o anterior continua ativo); se o
  keytab não corresponder ao service principal configurado, aparece um aviso. Depois disso, a página de login mostra o botão “Login do Windows (SSO)”.
  São aceitas somente identificações Kerberos do **realm permitido** (configuração
  `kerberos.realm`; em branco = o realm do service principal, ex.: `FIRMA.DE` de
  `HTTP/buchung.firma.de@FIRMA.DE`). Se **nenhum** realm puder ser determinado, o SSO
  é recusado. Se o LDAP estiver ativo, a identificação precisa ser encontrada no
  AD – caso contrário, o login por SSO é recusado.
- **As contas locais são protegidas contra AD/SSO:** um login por AD ou SSO nunca assume
  uma conta **local** de mesmo nome (ex.: `admin`); uma
  colisão desse tipo é recusada e registrada no log do backend.
- **Senha de bind salva e novo destino:** se você alterar servidor, porta,
  LDAPS/StartTLS ou a verificação do certificado, será necessário **informar novamente a senha de bind** ao salvar e ao usar “Testar
  conexão” – assim, a senha salva
  não pode ser enviada a outro servidor nem sem criptografia. Uma
  importação de configurações com outro destino **exclui** a senha salva e informa isso.
  O mesmo vale para a senha do servidor de e-mail (servidor, porta, criptografia).
- **Função padrão:** como função padrão para usuários do AD, só podem ser selecionadas funções
  cujas permissões de administração você tem.

## 7a. Versão, registro de alterações e visibilidade da ajuda

- A **versão** instalada aparece no rodapé de todas as páginas; o **Registro de alterações**
  está disponível para administradores com acesso total em *Ajuda*. As atualizações do banco de dados são feitas
  automaticamente na inicialização – a partir de qualquer versão anterior.
- O guia do usuário e o guia do administrador existem em todos os seis idiomas; os demais documentos, em alemão e inglês.
- Visibilidade dos documentos de ajuda: **Guia do usuário** para todos;
  **Guia do administrador, Visão geral dos recursos** para todos os administradores (inclusive os de áreas específicas);
  **Registro de alterações, Requisitos, Histórias de usuário, Referência do código-fonte** somente para **administradores com acesso total**
  (as três permissões de administração).

## 8. Servidor de e-mail e lembretes

Em *E-mail*, você configura:

- **Servidor SMTP** (host, porta, STARTTLS/SSL/sem criptografia, nome de usuário/senha,
  endereço do remetente).
- Opcionalmente, um **certificado de cliente** (certificado PEM + chave privada) para a
  autenticação no servidor de e-mail.
- **E-mails de lembrete**: ative-os e defina a antecedência em horas. Cada reserva gera
  no máximo um lembrete; quem o recebe é a pessoa para quem a reserva foi feita.
- **E-mail de teste** para verificar a configuração (salve antes).
