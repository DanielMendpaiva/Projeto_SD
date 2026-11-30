# Projeto RotaAlt - Sistemas Distribuídos (SD)

Sistema Django para gestão de transporte alternativo, linhas, veículos, reservas e passageiros.

## Rodar localmente com PostgreSQL no Docker

Pré-requisitos: Git, Python 3.10 ou superior e Docker Desktop com Docker Compose.

1. Clone o projeto e entre na pasta:

   ```powershell
   git clone <URL_DO_REPOSITORIO>
   cd Projeto_SD
   ```

2. Inicie o PostgreSQL:

   ```powershell
   docker compose up -d --wait db
   ```

3. Crie um ambiente Python e instale as dependências:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

4. Crie as tabelas e dados de exemplo e inicie o site:

   ```powershell
   python manage.py migrate
   python populate.py
   python manage.py runserver
   ```

O Django conecta por padrão a `127.0.0.1:5432`, banco `rotaalt`, usuário `rotaalt` e senha local `rotaalt_dev`. Esses valores são apenas para desenvolvimento. Para mudar, defina `POSTGRES_DB`, `PG_APP_USER`, `PG_APP_PASSWORD` e `PG_PORT` no ambiente antes de iniciar Docker e Django. Se o Django também rodar em um container da mesma rede Compose, configure `PG_HOST=db`.

O volume `postgres_data` mantém os dados quando o container é parado. `docker compose down` para e remove os containers; `docker compose down -v` também apaga o banco persistido.

## API REST

Todos os endpoints ficam sob `/api/v1/` e, por enquanto, são públicos e somente de leitura:

| Endpoint | O que retorna |
| --- | --- |
| `GET /api/v1/` | Índice navegável da API |
| `GET /api/v1/rotas/` e `GET /api/v1/rotas/{id}/` | Rotas ativas com paradas em ordem |
| `GET /api/v1/paradas/` e `GET /api/v1/paradas/{id}/` | Paradas ativas e suas coordenadas |
| `GET /api/v1/viagens/` e `GET /api/v1/viagens/{id}/` | Viagens agendadas |
| `GET /api/v1/clima/?latitude=-8.99&longitude=-39.91` | Clima atual para as coordenadas informadas |

O endpoint de clima consulta o serviço Open-Meteo. Coordenadas inválidas retornam HTTP 400; indisponibilidade do serviço externo retorna HTTP 502.

## Painel administrativo

Abra [http://localhost:8000/admin/](http://localhost:8000/admin/). Os dados de acesso dependem do usuário criado por `populate.py` ou por `python manage.py createsuperuser`.

## Banco e migrações

As migrações do Django criam as tabelas no PostgreSQL. Ao trocar do SQLite para PostgreSQL, `python manage.py migrate` cria o esquema, mas não copia os dados do arquivo SQLite antigo. Mantenha uma cópia desse arquivo se precisar consultar os dados locais anteriores.

SQLite ainda pode ser selecionado explicitamente para uso offline, definindo `DATABASE_ENGINE=sqlite`. Para voltar ao banco Docker, remova essa variável ou defina `DATABASE_ENGINE=postgresql`.

## Tabelas do projeto

Os modelos de negócio estão nos apps `contas`, `transporte` e `reservas`: perfil, operadores, veículos, motoristas, paradas, rotas, viagens, reservas e avaliações. O Django cria também as tabelas de usuários, permissões, sessões, administração e controle de migrações.
