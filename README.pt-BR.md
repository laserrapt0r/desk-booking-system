# Reserva de Mesas – sistema auto-hospedado para hot desking

[English](README.md) · [Deutsch](README.de.md) · **Português (Brasil)**

**Sistema de código aberto para reserva de mesas em escritórios com estações de trabalho
compartilhadas** (hot desking, desk sharing): a equipe reserva sua mesa em uma planta interativa, e
a administração desenha as plantas em um editor gráfico. Ele roda no seu próprio servidor com Docker
Compose e oferece login via Active Directory (LDAP, SSO Kerberos) ou contas locais, funções e
permissões, lista de presença voluntária e e-mails de lembrete. A interface está disponível em
alemão, inglês, francês, espanhol, italiano e português (Brasil). Resumo para gestores:
[visão geral dos recursos](docs/en/FEATURES.md) (em inglês).

![Planta com mesas livres, parcialmente ocupadas e ocupadas o dia inteiro](docs/bilder/floor-plan.png)

![Editor gráfico de plantas com uma sala selecionada e suas propriedades](docs/bilder/floor-plan-editor.png)

## Arquitetura

| Contêiner | Tecnologia | Finalidade |
|-----------|------------|------------|
| `frontend` | nginx + aplicativo web estático (HTML/CSS/JS, módulos ES) | Interface do usuário, proxy reverso para a API |
| `backend` | Python 3.12, FastAPI, SQLAlchemy | API REST, autenticação, lógica de negócio |
| `db` | PostgreSQL 16 (código aberto) | Armazenamento de dados |

## Início rápido

```bash
git clone https://github.com/laserrapt0r/desk-booking-system.git
cd desk-booking-system
cp .env.example .env       # defina as três senhas/chaves neste arquivo!
docker compose up -d --build
```

Aplicativo: **http://localhost:8080** – para o primeiro login e a operação no dia a dia, veja
[docs/en/OPERATIONS.md](docs/en/OPERATIONS.md) (em inglês; senha inicial, backup, HTTPS, Kerberos).

Defina `APP_LANGUAGE=pt` no `.env` antes da primeira inicialização para obter dados de exemplo em
português e ter o português como idioma padrão; sem isso, os dados de exemplo são criados em alemão.
`TIMEZONE` define o fuso horário (padrão: `Europe/Berlin`; no Brasil, por exemplo,
`America/Sao_Paulo`); cada unidade pode ter o seu.

Na primeira inicialização, são criados dois corredores de exemplo – cada um com 14 salas ao longo do
corredor (7 de frente para 7) e 2 ou 4 mesas por sala, frente a frente à esquerda e à direita (sem
escaninhos por padrão). Você pode alterá-los no editor gráfico, em *Administração*.

## Documentação

- [Guia do usuário](docs/pt/GUIA_DO_USUARIO.md) – uso no dia a dia (no aplicativo, em “Ajuda”, para todos)
- [Guia do administrador](docs/pt/GUIA_DO_ADMINISTRADOR.md) – administração dentro do aplicativo (visível ali somente para administradores)
- [Manual de operação](docs/en/OPERATIONS.md) (em inglês) – instalação e operação do sistema (propositalmente **não** disponível no aplicativo)
- [Requisitos](docs/en/REQUIREMENTS.md) (em inglês) · [Histórias de usuário](docs/en/USER_STORIES.md) (em inglês) · [Referência do código-fonte](docs/en/SOURCE_REFERENCE.md) (em inglês)
- Guias do usuário e do administrador em outros idiomas: [inglês](docs/en/), [alemão](docs/), [francês](docs/fr/), [espanhol](docs/es/), [italiano](docs/it/)
- [Registro de alterações](docs/en/CHANGELOG.md) (em inglês) · [Licenças de terceiros](docs/en/LICENCES.md) (em inglês)
- [Testes](tests/README.md) (em alemão) – mais de 300 testes automatizados (API, login via LDAP/Kerberos, navegador)

## Principais recursos

- Reserva por dia ou por hora em uma planta interativa com **zoom** (SVG), em uma visualização em
  lista acessível ou por meio de uma **lista filtrável de salas livres** (ex.: altura regulável, pelo
  menos 2 monitores)
- A planta mostra as salas ao longo do corredor, os **monitores sobre as mesas** e um **ícone ↕**
  para mesas com altura regulável
- “Minhas reservas” com cancelamento; reserva para outras pessoas (usuários do AD ou pessoas externas)
- **Reservas em série** com prévia (permissão por função); reservas como **arquivo ou assinatura de
  calendário**; **ocupação** por área sem dados pessoais
- Editor gráfico de plantas: **área de desenho que se estende em todas as direções** (ajusta-se
  automaticamente), **zoom com a roda do mouse e deslocamento com o botão do meio**, salas com
  **comprimento das paredes em metros** (digitado ou definido **arrastando as paredes, com encaixe**),
  corredores que **fazem curvas em ângulo** (polilinha), arrastar e soltar, **alças de rotação e de
  tamanho**, **tecla Del e desfazer (Ctrl+Z)**, escadas/portas/janelas/armários/**escaninhos** em
  qualquer cor, **dimensões padrão configuráveis**, regras de posicionamento (mesas somente em salas,
  sem sobreposição), **alinhamento com linhas-guia** e espaçamento uniforme, também em salas
  inclinadas; exportação/importação em JSON
- Administração de todos os recursos: usuários, funções/permissões, mapeamento de grupos do AD,
  LDAP/Kerberos, catálogo de parâmetros, regras de reserva, servidor de e-mail (inclusive com
  certificado de cliente), e-mails de lembrete
- **Página inicial**: reservas de hoje com opção de liberar; **lista de presença** para registrar
  presença ou ausência (opcionalmente com o número da sala); presença automática opcional por reserva
  (desativada por padrão, horário ajustável, zerada no fim do dia – sem histórico)
- **Calendário**: o dia de hoje vem pré-selecionado (no fim de semana, a segunda-feira); feriados de
  mais de 200 países e suas regiões, definidos por unidade; para a Alemanha, também selecionáveis
  individualmente; é possível cadastrar dias de folga próprios; antecedência máxima padrão de 4 semanas
- **Várias unidades em países diferentes**: cada unidade tem país, região e fuso horário próprios; as
  reservas sempre valem no horário local da unidade
- **Estrutura predial**: unidades (com endereço) → andares ordenáveis → corredores ordenáveis; mesas de
  reunião (reserváveis ou não), projetores por sala, **mesas fixas** (atribuídas permanentemente a
  usuários locais/do AD), servidores/copiadoras/armários de material de escritório e ícones de
  extintor/desfibrilador/primeiros socorros no editor
- **Contas**: redefinição de senha por e-mail, troca de senha obrigatória no próximo login, atributos
  LDAP configuráveis (UUID, UPN, nome/sobrenome, nome de exibição, e-mail)
- **Feedback**: sugestões com votação por 👍; relatos de erro com capturas de tela e acompanhamento de
  status para administradores; configurações exportáveis e importáveis em JSON
- Segurança: hashes de senha com Argon2, sessões no servidor (HttpOnly/SameSite), tokens CSRF,
  parametrização via ORM contra injeção de SQL, CSP restritiva, proteção contra força bruta;
  **privacidade e segurança por padrão**
- Projetado para acessibilidade conforme a BITV 2.0 (a norma alemã de acessibilidade) e as WCAG 2.1 AA;
  responsivo (computadores e smartphones iOS)

## Desenvolvimento

```bash
# Acompanhar os logs
docker compose logs -f backend

# Console do banco de dados
docker compose exec db psql -U deskbooking deskbooking
```

O arquivo `.env` contém a senha do banco de dados, a chave secreta e a senha inicial do administrador.

## Observação sobre IA

Este software foi desenvolvido com a ajuda de **inteligência artificial**: grande parte do
código-fonte, dos testes e da documentação foi escrita e verificada pelo Claude (Anthropic) conforme
as especificações do responsável pelo projeto; essa participação está registrada no histórico do Git.
Testes automatizados e verificações de segurança são executados a cada alteração. Mesmo assim, código
gerado por IA pode conter erros – faça suas próprias verificações antes de usá-lo com dados reais.

O **aplicativo em si não contém recursos de IA** e não envia dados a serviços de IA.

## Licença

Este projeto é distribuído sob a [Licença MIT](LICENSE): você pode usá-lo, modificá-lo e
redistribuí-lo livremente, inclusive para fins comerciais, desde que o texto da licença seja mantido.
Não há garantia.

Sinalização de emergência e de proteção contra incêndio conforme a ISO 7010: Wikimedia Commons, por
MaxxL, AnonMoos, M!dgard e Clemenspool (domínio público ou CC0), veja
[pictogramas](docs/en/LICENCES.md#pictograms) (em inglês).

Os componentes de terceiros utilizados estão sujeitos às suas próprias licenças, em geral permissivas
(MIT, BSD, Apache-2.0, ISC, PostgreSQL License); `ldap3` e `psycopg` estão sob a **LGPL-3.0**. A lista
completa e o que considerar ao redistribuir estão em [docs/en/LICENCES.md](docs/en/LICENCES.md) (em inglês).
