.PHONY: help ps logs restart clean test

help:
	@echo "Financial RAG Assistant - Make Commands"
	@echo "======================================="
	@echo "  make ps       - View all container status"
	@echo "  make logs     - View all container logs"
	@echo "  make restart  - Restart all containers"
	@echo "  make clean    - Stop and remove all containers and volumes"
	@echo "  make test     - Run tests"

ps:
	docker-compose ps

logs:
	docker-compose logs --tail=100

restart:
	docker-compose restart

clean:
	docker-compose down -v

test:
	pytest tests/ -v
