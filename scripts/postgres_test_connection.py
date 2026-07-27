"""Testa a conexao com o PostgreSQL/Neon configurado em EXPEDIRE_POSTGRES_DSN."""

from __future__ import annotations

import psycopg

from postgres_common import postgres_dsn


def main() -> int:
    with psycopg.connect(postgres_dsn(), connect_timeout=20) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    current_database(),
                    current_user,
                    version()
                """
            )
            database, user, version = cursor.fetchone()
    print(f"Conexao OK: database={database}, user={user}")
    print(version)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
