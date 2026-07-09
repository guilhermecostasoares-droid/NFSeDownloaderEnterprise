from app.services.logger_service import LoggerService

logger = LoggerService()

logger.info("Teste de log INFO")

logger.success("Teste de log SUCCESS")

logger.warning("Teste de log WARNING")

logger.error("Teste de log ERROR")
