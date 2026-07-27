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
        digest = hashlib.sha256("segredo".encode("utf-8")).hexdigest()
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
