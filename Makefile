# Hardware Management System - Makefile
# Common operations for development and deployment
# Supports both Docker and Podman

.PHONY: help build start stop restart status logs clean backup restore test podman-start podman-stop

# Detect container runtime
CONTAINER_RUNTIME := $(shell command -v podman >/dev/null 2>&1 && echo podman || echo docker)
COMPOSE_CMD := $(shell \
	if [ "$(CONTAINER_RUNTIME)" = "podman" ]; then \
		if command -v podman-compose >/dev/null 2>&1; then \
			echo podman-compose; \
		else \
			echo "podman compose"; \
		fi; \
	else \
		echo docker-compose; \
	fi)
COMPOSE_FILE := $(shell [ "$(CONTAINER_RUNTIME)" = "podman" ] && echo podman-compose.yml || echo docker-compose.yml)
COMPOSE_PROD_FILE := $(shell [ "$(CONTAINER_RUNTIME)" = "podman" ] && echo podman-compose.prod.yml || echo docker-compose.prod.yml)

# Default target
help: ## Show this help message
	@echo "Hardware Management System - Available Commands ($(CONTAINER_RUNTIME)):"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'
	@echo ""
	@echo "Container Runtime: $(CONTAINER_RUNTIME)"
	@echo "Compose Command: $(COMPOSE_CMD)"
	@echo ""
	@echo "Examples:"
	@echo "  make start          # Start development environment"
	@echo "  make start-prod     # Start production environment"
	@echo "  make logs           # Follow all logs"
	@echo "  make logs-app       # Follow app logs only"
	@echo ""
	@echo "Podman-specific:"
	@echo "  make podman-start   # Force Podman usage"
	@echo "  make podman-systemd # Generate systemd services"

# Build and Development
build: ## Build container images
	$(COMPOSE_CMD) -f $(COMPOSE_FILE) build

start: ## Start development environment
	@echo "🚀 Starting Hardware Management System (Development - $(CONTAINER_RUNTIME))..."
	$(COMPOSE_CMD) -f $(COMPOSE_FILE) up -d
	@$(MAKE) wait-for-services
	@$(MAKE) status

start-prod: ## Start production environment
	@echo "🚀 Starting Hardware Management System (Production - $(CONTAINER_RUNTIME))..."
	$(COMPOSE_CMD) -f $(COMPOSE_FILE) -f $(COMPOSE_PROD_FILE) up -d
	@$(MAKE) wait-for-services
	@$(MAKE) status

stop: ## Stop all services
	@echo "🛑 Stopping all services..."
	$(COMPOSE_CMD) -f $(COMPOSE_FILE) down

restart: ## Restart all services
	@$(MAKE) stop
	@sleep 2
	@$(MAKE) start

restart-prod: ## Restart production services
	@$(MAKE) stop
	@sleep 2
	@$(MAKE) start-prod

# Podman-specific commands
podman-start: ## Force start with Podman (development)
	@echo "🚀 Starting with Podman (Development)..."
	./deploy-podman.sh start

podman-start-prod: ## Force start with Podman (production)
	@echo "🚀 Starting with Podman (Production)..."
	./deploy-podman.sh start prod

podman-stop: ## Force stop with Podman
	@echo "🛑 Stopping with Podman..."
	./deploy-podman.sh stop

podman-systemd: ## Generate systemd service files (Podman only)
	@echo "🔧 Generating systemd service files..."
	./deploy-podman.sh systemd

# Monitoring
status: ## Show service status
	@echo "📊 Service Status ($(CONTAINER_RUNTIME)):"
	$(COMPOSE_CMD) -f $(COMPOSE_FILE) ps
	@echo ""
	@if [ "$(CONTAINER_RUNTIME)" = "podman" ]; then \
		echo "🐳 Podman containers:"; \
		podman ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"; \
	else \
		echo "🐳 Docker containers:"; \
		docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"; \
	fi
	@echo ""
	@echo "🌐 Access URLs:"
	@echo "   Web Interface: http://localhost"
	@echo "   Direct App: http://localhost:5000"
	@echo "   Health Check: http://localhost/health"

logs: ## Follow all service logs
	$(COMPOSE_CMD) -f $(COMPOSE_FILE) logs -f

logs-app: ## Follow application logs only
	$(COMPOSE_CMD) -f $(COMPOSE_FILE) logs -f hardware-app

logs-db: ## Follow database logs only
	$(COMPOSE_CMD) -f $(COMPOSE_FILE) logs -f postgres

logs-nginx: ## Follow nginx logs only
	$(COMPOSE_CMD) -f $(COMPOSE_FILE) logs -f nginx

# Database Operations
backup: ## Create database backup
	@echo "💾 Creating database backup..."
	@mkdir -p backup
	$(COMPOSE_CMD) -f $(COMPOSE_FILE) exec -T postgres pg_dump -U admin hardware_mgmt > backup/hardware_mgmt_$$(date +%Y%m%d_%H%M%S).sql
	@echo "✅ Backup completed: backup/hardware_mgmt_$$(date +%Y%m%d_%H%M%S).sql"

restore: ## Restore database from latest backup
	@echo "🔄 Restoring from latest backup..."
	@LATEST_BACKUP=$$(ls -t backup/*.sql | head -n1); \
	if [ -z "$$LATEST_BACKUP" ]; then \
		echo "❌ No backup files found in backup/"; \
	else \
		echo "Restoring from: $$LATEST_BACKUP"; \
		$(COMPOSE_CMD) -f $(COMPOSE_FILE) exec -T postgres psql -U admin hardware_mgmt < "$$LATEST_BACKUP"; \
		echo "✅ Database restored successfully"; \
	fi

db-shell: ## Connect to database shell
	$(COMPOSE_CMD) -f $(COMPOSE_FILE) exec postgres psql -U admin hardware_mgmt

# Maintenance
clean: ## Clean up containers and networks
	@echo "🧹 Cleaning up..."
	$(COMPOSE_CMD) -f $(COMPOSE_FILE) down --remove-orphans
	@if [ "$(CONTAINER_RUNTIME)" = "podman" ]; then \
		podman system prune -f; \
	else \
		docker system prune -f; \
	fi
	@echo "✅ Cleanup completed"

clean-all: ## Clean up everything including volumes
	@echo "🧹 Cleaning up everything (including data)..."
	@read -p "Are you sure? This will delete all data! (y/N): " confirm && [ "$$confirm" = "y" ]
	$(COMPOSE_CMD) -f $(COMPOSE_FILE) down -v --remove-orphans
	@if [ "$(CONTAINER_RUNTIME)" = "podman" ]; then \
		podman system prune -af; \
	else \
		docker system prune -af; \
	fi
	@echo "✅ Complete cleanup done"

# Development
dev-setup: ## Setup development environment
	@echo "🔧 Setting up development environment..."
	@if [ ! -f .env ]; then cp .env.example .env; echo "📝 Created .env file from template"; fi
	@mkdir -p uploads logs ssl backup
	pip install -r requirements.txt
	@echo "✅ Development environment ready"

test: ## Run tests (when implemented)
	@echo "🧪 Running tests..."
	# Add test commands here
	@echo "✅ Tests completed"

# Health Checks
health: ## Check application health
	@echo "❤️ Checking application health..."
	@curl -s http://localhost/health | python -m json.tool || echo "❌ Health check failed"

wait-for-services: ## Wait for services to be ready
	@echo "⏳ Waiting for services to be ready..."
	@timeout=60; \
	while [ $$timeout -gt 0 ]; do \
		if $(COMPOSE_CMD) -f $(COMPOSE_FILE) exec -T postgres pg_isready -U admin -d hardware_mgmt >/dev/null 2>&1; then \
			break; \
		fi; \
		echo -n "."; \
		sleep 2; \
		timeout=$$((timeout-2)); \
	done; \
	if [ $$timeout -le 0 ]; then \
		echo "\n❌ Database failed to start"; \
		exit 1; \
	fi
	@echo "\n✅ Database is ready"
	@timeout=60; \
	while [ $$timeout -gt 0 ]; do \
		if curl -sf http://localhost:5000/health >/dev/null 2>&1; then \
			break; \
		fi; \
		echo -n "."; \
		sleep 2; \
		timeout=$$((timeout-2)); \
	done; \
	if [ $$timeout -le 0 ]; then \
		echo "\n❌ Application failed to start"; \
		exit 1; \
	fi
	@echo "\n✅ Application is ready"

# Production helpers
scale: ## Scale application horizontally (usage: make scale replicas=3)
	@replicas=$${replicas:-2}; \
	echo "📈 Scaling application to $$replicas replicas..."; \
	$(COMPOSE_CMD) -f $(COMPOSE_FILE) up -d --scale hardware-app=$$replicas

update: ## Pull latest images and restart
	@echo "🔄 Updating services..."
	@if [ "$(CONTAINER_RUNTIME)" = "podman" ]; then \
		podman pull docker.io/postgres:15-alpine; \
		podman pull docker.io/nginx:alpine; \
	else \
		docker-compose pull; \
	fi
	@$(MAKE) restart
	@echo "✅ Update completed"