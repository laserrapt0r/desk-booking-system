# Reserva de Mesas – sistema auto-hospedado para hot desking

[English](README.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Español](README.es.md) · [Italiano](README.it.md) · **Português (Brasil)**

**Sistema de código aberto para reserva de mesas em escritórios com estações de trabalho
compartilhadas** (hot desking, desk sharing): a equipe reserva sua mesa em uma planta interativa, e
a administração desenha as plantas em um editor gráfico. Ele roda no seu próprio servidor com Docker
Compose e oferece login via Active Directory (LDAP, SSO Kerberos) ou contas locais, funções e
permissões, lista de presença voluntária e e-mails de lembrete. A interface está disponível em
alemão, inglês, francês, espanhol, italiano e português (Brasil). Resumo para gestores:
[visão geral dos recursos](docs/en/FEATURES.md) (em inglês).

![Página de reservas com as reservas de hoje, a presença, a escolha da data e a planta de um corredor](docs/bilder/en-buchen.png)

<table>
<tr>
<td width="40%" valign="top"><img src="docs/bilder/en-editor.png" alt="Editor gráfico de plantas com uma sala selecionada e suas propriedades"></td>
<td width="37%" valign="top"><img src="docs/bilder/en-meine-buchungen.png" alt="Minhas reservas: lista para cancelar ou adicionar ao calendário"><br><img src="docs/bilder/en-einstellungen.png" alt="Administração: configurações de reservas e do sistema"></td>
<td width="23%" valign="top"><img src="docs/bilder/en-handy.png" alt="Página de reservas no celular"></td>
</tr>
<tr><td align="center">Editor de plantas</td><td align="center">Minhas reservas e configurações</td><td align="center">No celular</td></tr>
</table>

## Recursos

### Reservas

- **Planta interativa** com zoom; cada mesa mostra seu status em cor e texto
- **Visualização em lista** com busca e filtros: dois monitores, dock station, altura regulável, webcam, projetor, sala individual
- Reserva por dia ou por hora – para si, para colegas ou para visitantes externos
- **Reservas em série** nos dias da semana escolhidos, a cada uma a quatro semanas, com prévia
- “Minhas reservas” com cancelamento, **arquivo ou assinatura de calendário**, e-mails de lembrete
- **Lista de presença** voluntária com número da sala, apagada toda noite

### Editor de plantas

- Desenhe escritórios **em escala**: salas com qualquer número de cantos, corredores, paredes, portas, janelas, móveis – mais de 50 tipos de objeto, além dos seus próprios com imagem
- Arrastar e soltar com **encaixe, linhas-guia, alinhamento e espaçamento uniforme**, também em salas inclinadas
- Valores exatos em metros e graus, seleção múltipla, copiar e colar, desfazer
- Verifica a planta: mesas somente dentro de salas, sem móveis sobrepostos
- **Rascunhos** que só entram no ar ao serem publicados; importação e exportação em JSON

### Unidades e calendário

- Unidades, andares e áreas; cada unidade tem **país, região e fuso horário** próprios
- **Feriados** de mais de 200 países, além de dias de folga próprios
- Horários reserváveis, antecedência máxima e limites diários configuráveis

### Administração

- Usuários, **funções com permissões individuais** e mapeamento de grupos do Active Directory
- **Mesas fixas** para pessoas específicas, catálogo de equipamentos, mesas de reunião
- **Ocupação** por área e dia da semana, sem dados pessoais
- Sugestões com votação (opcional, ativável por função), relatos de erro com capturas de tela
- Servidor de e-mail, inclusive com certificado de cliente; configurações exportáveis e importáveis
- **Logotipo** próprio, aviso legal e política de privacidade; **antivírus** (ClamAV) opcional para imagens enviadas

### Login

- Contas locais com redefinição de senha por e-mail
- **Active Directory** via LDAP/LDAPS e **login único do Windows** (Kerberos)

### Segurança, privacidade e acessibilidade

- Hashes de senha com Argon2, sessões no servidor, proteção CSRF, política de segurança de conteúdo restritiva, bloqueio após tentativas malsucedidas
- Privacidade por padrão: nomes podem ser ocultados, reservas são excluídas 30 dias após o término, nada é carregado de servidores de terceiros
- Projetado para as **WCAG 2.1 AA** e a BITV 2.0 (a norma alemã de acessibilidade); funciona no computador e no smartphone
- **Seis idiomas**: português (Brasil), inglês, alemão, francês, espanhol, italiano – selecionáveis por pessoa, função ou instalação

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
