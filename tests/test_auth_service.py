import hashlib
import unittest

from app.services.auth_service import AuthService


class AuthServiceTests(unittest.TestCase):
    def test_authenticates_default_admin_when_no_users_configured(self):
        user = AuthService({}).authenticate("admin", "admin")

        self.assertIsNotNone(user)
        self.assertEqual("admin", user["username"])

    def test_rejects_invalid_password(self):
        service = AuthService(
            {
                "auth": {
                    "users": [
                        {"username": "ana", "password": "correta", "name": "Ana"}
                    ]
                }
            }
        )

        self.assertIsNone(service.authenticate("ana", "errada"))

    def test_accepts_sha256_password_hash(self):
        digest = hashlib.sha256(b"segredo").hexdigest()
        service = AuthService(
            {
                "auth": {
                    "users": [
                        {
                            "username": "operador",
                            "password_hash": digest,
                            "name": "Operador",
                        }
                    ]
                }
            }
        )

        user = service.authenticate("operador", "segredo")

        self.assertEqual("Operador", user["name"])

    def test_authenticates_sheet_user_by_first_name_and_senha(self):
        service = AuthService(
            {},
            sheet_users=[
                {
                    "Nome": "Guilherme Costa Soares",
                    "Usuário": "Guilherme Costa Soares",
                    "Senha": "expedire123",
                    "Função": "Coordenador de Logística",
                    "Email": "guilherme@example.com",
                }
            ],
        )

        user = service.authenticate("guilherme", "expedire123")

        self.assertIsNotNone(user)
        self.assertEqual("Guilherme", user["username"])
        self.assertEqual("Guilherme Costa Soares", user["name"])

    def test_authenticates_by_email_alias(self):
        digest = AuthService.hash_password("segredo")
        service = AuthService(
            {
                "auth": {
                    "users": [
                        {
                            "username": "gui",
                            "email": "guilherme@example.com",
                            "password_hash": digest,
                        }
                    ]
                }
            }
        )

        user = service.authenticate("guilherme@example.com", "segredo")

        self.assertIsNotNone(user)
        self.assertEqual("gui", user["username"])

    def test_public_user_includes_enterprise_access_metadata(self):
        service = AuthService(
            {},
            sheet_users=[
                {
                    "Nome": "Guilherme Costa Soares",
                    "Usuário": "Guilherme",
                    "Senha": "expedire123",
                    "Função": "Coordenador de Logística",
                    "Departamento": "Operações",
                    "Perfil de Acesso": "Administrador",
                    "EmpresaPadrao": "cmp_jml",
                    "FilialPadrao": "br_ba",
                    "Empresas de Acesso": "cmp_jml, cmp_nephos",
                    "Filiais de Acesso": "br_ba; br_mg",
                }
            ],
        )

        user = service.authenticate("guilherme", "expedire123")

        self.assertEqual("cmp_jml", user["company_id"])
        self.assertEqual("br_ba", user["branch_id"])
        self.assertEqual("Coordenador de Logística", user["function_name"])
        self.assertEqual("Operações", user["department"])
        self.assertEqual("Administrador", user["access_profile"])
        self.assertEqual(["cmp_jml", "cmp_nephos"], user["companies_access"])
        self.assertEqual(["br_ba", "br_mg"], user["branches_access"])

    def test_users_without_scope_default_to_tsgjml(self):
        user = AuthService(
            {"auth": {"users": [{"username": "ana", "password": "123"}]}}
        ).authenticate("ana", "123")

        self.assertEqual("tsgjml", user["company_id"])
        self.assertEqual("tsgjml-matriz", user["branch_id"])
        self.assertEqual(["tsgjml"], user["companies_access"])
        self.assertEqual(["tsgjml-matriz"], user["branches_access"])

    def test_branch_access_records_link_login_user_to_scope(self):
        digest = AuthService.hash_password("segredo")
        service = AuthService(
            {"auth": {"users": [{"username": "gui", "password_hash": digest}]}},
            branch_accesses=[
                {
                    "user_id": "gui",
                    "company_id": "tsgjml",
                    "branch_id": "tsgjml-matriz",
                    "active": 1,
                }
            ],
        )

        user = service.authenticate("gui", "segredo")

        self.assertEqual("tsgjml", user["company_id"])
        self.assertEqual("tsgjml-matriz", user["branch_id"])

    def test_marks_user_without_password_as_first_access(self):
        service = AuthService(
            {
                "auth": {
                    "users": [
                        {"username": "novo", "name": "Usuario Novo"}
                    ]
                }
            }
        )

        user = service.find_user("novo")

        self.assertTrue(AuthService.requires_password_setup(user))


if __name__ == "__main__":
    unittest.main()
