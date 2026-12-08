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
- **Cadastro e login** com validação de CPF, CNPJ (opcional), e-mail e nome de usuário; senhas com hash.
- **Quatro papéis** com permissões próprias (`link/roles.py`): voluntário, embaixador, dono de projeto e gerente.
- **Projetos sociais**: busca por nome, filtro por cidade e área de atuação, página do projeto com demandas e relatórios.
- **Dono de projeto**: cadastra e edita projetos (que passam por aprovação da gestão), publica demandas e relatórios semestrais e aprova candidaturas de voluntários.
- **Voluntário / embaixador**: candidata-se a projetos e registra doações.
- **Gerente**: aprova projetos no painel. Também é possível gerenciar tudo pelo `/admin/`.
- **Embaixadores**: listagem com filtro por cidade.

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
`dona_leitura`, `voluntario` e `embaixador` (senha `link12345`) e dois projetos de exemplo.

Para rodar os testes: `python manage.py test` (dentro da pasta `link/`).

## Estrutura
```
Templates/        páginas HTML (base.html + uma por tela)
static/           CSS (Bootstrap + link.css com a identidade do LINK)
link/link/        configurações do Django, URLs e papéis (roles.py)
link/link_app/    modelos, formulários, views, validações (CPF/CNPJ/e-mail/usuário) e testes
```

## Configuração para produção
Defina as variáveis de ambiente `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0` e
`DJANGO_ALLOWED_HOSTS` (hosts separados por vírgula).

## Observações
- Embaixador e gerente não podem ser escolhidos no cadastro: a gestão concede esses papéis pelo `/admin/`
  (campo "Tipo de usuário").
- O registro de doação informa o responsável pelo projeto; o pagamento em si é combinado diretamente com o projeto.
