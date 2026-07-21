class ServiceRecipientService:
    """Regras de negócio para cadastro de tomadores de serviço."""

    EDITABLE_FIELDS = (
        "code",
        "document",
        "municipal_registration",
        "name",
        "address_street",
        "address_number",
        "address_complement",
        "address_district",
        "address_city",
        "address_state",
        "address_zip",
        "municipality_code",
    )

    @classmethod
    def normalize_values(cls, values: dict) -> dict:
        normalized = {}
        for field in cls.EDITABLE_FIELDS:
            value = values.get(field, "")
            normalized[field] = cls._clean_text(value)

        normalized["document"] = cls.normalize_document(normalized["document"])
        normalized["code"] = cls.normalize_code(normalized["code"])
        normalized["address_state"] = normalized["address_state"].upper()
        normalized["address_zip"] = cls.normalize_zip(normalized["address_zip"])
        normalized["municipality_code"] = cls.normalize_number(
            normalized["municipality_code"]
        )
        return normalized

    @classmethod
    def validate_values(cls, values: dict, *, exclude_id: int | None = None) -> list[str]:
        errors = []

        if not values.get("code"):
            errors.append("Informe o código do tomador.")
        if not values.get("document"):
            errors.append("Informe o CNPJ/CPF do tomador.")
        elif len(values["document"]) not in (11, 14):
            errors.append("CNPJ/CPF deve conter 11 ou 14 dígitos.")
        if not values.get("name"):
            errors.append("Informe a razão social do tomador.")
        if values.get("address_state") and len(values["address_state"]) != 2:
            errors.append("UF deve conter 2 letras.")

        if exclude_id is not None:
            _ = exclude_id

        return errors

    @staticmethod
    def _clean_text(value) -> str:
        return str(value or "").strip()

    @classmethod
    def normalize_document(cls, value) -> str:
        return cls.normalize_number(value)

    @classmethod
    def normalize_code(cls, value) -> str:
        text = cls._clean_text(value)
        if not text:
            return ""
        if text.endswith(".0") and text[:-2].isdigit():
            text = text[:-2]
        if text.isdigit():
            return str(int(text))
        return text

    @classmethod
    def normalize_zip(cls, value) -> str:
        digits = cls.normalize_number(value)
        if not digits:
            return ""
        return digits.zfill(8)[:8]

    @classmethod
    def normalize_number(cls, value) -> str:
        text = cls._clean_text(value)
        if not text:
            return ""
        digits = "".join(char for char in text if char.isdigit())
        if not digits:
            return ""
        return str(int(digits))

    @staticmethod
    def format_document(document: str) -> str:
        digits = "".join(char for char in str(document or "") if char.isdigit())
        if len(digits) == 14:
            return (
                f"{digits[:2]}.{digits[2:5]}.{digits[5:8]}/"
                f"{digits[8:12]}-{digits[12:]}"
            )
        if len(digits) == 11:
            return f"{digits[:3]}.{digits[3:6]}.{digits[6:9]}-{digits[9:]}"
        return document
