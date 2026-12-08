# LINK Community
Olá, somos o grupo Link, estudantes do terceiro período de ciencias da computação
da instituição de ensino superior CESAR Schoool.

Neste repositório, você pode encontrar a solução que está sendo desenvolvida por nós atualmente, 
a *LINK Community!* ela tem por objetivo conectar pessoas e projetos sociais, evidenciando suas áreas de atuação e corroborando para a criação de um ambiente sovial mais colaborativo, seguindo a filosofia do nosso cliente, os Caçadores de bons exemplos.

-------------------------------------------------------------------------------------------------------
# Colaboradores:
Isabela Spinelli: bela975 (github) <br />
Maria Júlia Pessoa: mariajuliapessoa (github) <br />
Maria Luísa Arruda: MaluArr (github) <br />
Nicolas Miranda: NicolasSenna (github) <br />
Marina Frias: marinaffsc (github) <br />
Ester Carvalho: ester-acm (github)

-------------------------------------------------------------------------------------------------------
# Funcionalidades
**Para quem participa**
- Cadastro e login com validação de CPF, CNPJ (opcional), e-mail e nome de usuário; confirmação de e-mail e recuperação de senha.
- **Mapa** interativo e **busca** de projetos por texto, cidade e área, com ordenação e paginação.
- Página do projeto com foto de capa, galeria, demandas (com status e prazo), relatórios, metas, contatos e **compartilhamento** (WhatsApp, Facebook, X, copiar link).
- **Voluntariado** com aprovação do dono, **horas registradas**, **selos** de reconhecimento e **certificado em PDF**.
- **Doação via Pix**: o site gera o QR Code e o "copia e cola" com o valor, direto para a chave Pix do projeto; o dono confirma o recebimento.
- **Avaliações** (somente de quem participou do projeto), com moderação.
- **Notificações** no site e por e-mail; candidatura a **embaixador**.
- Tema claro/escuro, layout responsivo e recursos de acessibilidade.

**Para donos de projeto:** cadastro e edição (com aprovação da gestão), logo, capa e galeria, demandas, relatórios semestrais com lembrete, aprovação de voluntários, registro de horas e confirmação de doações.

**Para a gestão:** painel com números e gráficos, aprovação de projetos e embaixadores, moderação de avaliações e exportação em CSV (projetos, doações, voluntários).

**Transparência e segurança:** Política de Privacidade e Termos de Uso, aceite no cadastro, **download dos seus dados** e **exclusão de conta** (LGPD), bloqueio após tentativas de login erradas, cabeçalhos de segurança em produção e **API pública somente leitura** (`/api/`).

-------------------------------------------------------------------------------------------------------
# Instruções de uso:
Requisitos: Python 3.10 ou superior.

```bash
# 1. criar e ativar o ambiente virtual
python -m venv .venv
.venv\Scripts\activate          # Windows (PowerShell: .\.venv\Scripts\Activate.ps1)
source .venv/bin/activate        # Linux / macOS

# 2. instalar as dependências
pip install -r requirements.txt

# 3. criar o banco de dados
cd link
python manage.py migrate

# 4. (opcional) dados de exemplo e um administrador
python manage.py popular_demo
python manage.py createsuperuser

# 5. rodar o site
python manage.py runserver
```

Acesse http://127.0.0.1:8000/. O comando `popular_demo` cria os usuários `gerente`, `dono_horta`,
`dona_leitura`, `voluntario` e `embaixador` (senha `link12345`), dois projetos, horas, uma doação e
depoimentos **de exemplo**. Em desenvolvimento os e-mails aparecem no terminal.

Testes: `python manage.py test` (dentro de `link/`). A cada push o GitHub Actions roda os testes (`.github/workflows/ci.yml`).

## Estrutura
```
Templates/        páginas HTML (base.html + uma por tela)
static/           Bootstrap 5.3 (vendor/), link.css (identidade visual), js/link.js, logo e imagens
link/link/        configurações do Django, URLs e papéis (roles.py)
link/link_app/    modelos, formulários, views, validações, Pix, certificado, API e testes
```

## Publicar na internet (Render, com PostgreSQL)
1. Crie uma conta em https://render.com e conecte este repositório do GitHub.
2. **New → Blueprint** e selecione o repositório: o `render.yaml` cria o site e o banco PostgreSQL.
3. Depois do primeiro deploy, defina `SITE_URL` com a URL final (ex.: `https://link-community.onrender.com`).
4. No *Shell* do serviço: `cd link && python manage.py createsuperuser`.

Variáveis de ambiente (veja `.env.example`): `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS`,
`CSRF_TRUSTED_ORIGINS`, `SITE_URL`, `DATABASE_URL` e, para e-mails reais, `EMAIL_HOST`, `EMAIL_PORT`,
`EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`. `SENTRY_DSN` ativa o monitoramento de erros.

Atenção: o plano gratuito do Render tem disco temporário, então **fotos enviadas somem** a cada novo deploy.
Para uso real, anexe um Disk persistente (pago) ou migre os uploads para um armazenamento externo (S3, Cloudinary).
Agende também `python manage.py lembretes_relatorios` (semanal) para avisar donos com relatório atrasado.

## Observações
- Embaixador e gerente não podem ser escolhidos no cadastro: voluntários se candidatam a embaixador pelo painel
  (a gestão aprova) e gerentes são definidos no `/admin/` (campo "Tipo de usuário").
- O Pix usa o padrão BR Code estático: o dinheiro vai direto para a chave do projeto, sem gateway. O LINK
  não processa pagamentos; o dono confirma o recebimento na plataforma.
- A Política de Privacidade e os Termos são documentos-base: recomenda-se revisão jurídica antes do lançamento.
