#!/bin/bash

# Hardware Management System Startup Script
# This script helps you quickly deploy the Hardware Management System

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Print colored output
print_info() {
    echo -e "${BLUE}ℹ️  $1${NC}"
}

print_success() {
    echo -e "${GREEN}✅ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

print_error() {
    echo -e "${RED}❌ $1${NC}"
}

# Check if Docker is installed and running
check_docker() {
    print_info "Checking Docker installation..."
    
    if ! command -v docker &> /dev/null; then
        print_error "Docker is not installed. Please install Docker Desktop first."
        echo "Download from: https://www.docker.com/products/docker-desktop"
        exit 1
    fi
    
    if ! docker info &> /dev/null; then
        print_error "Docker is not running. Please start Docker Desktop."
        exit 1
    fi
    
    print_success "Docker is installed and running"
}

# Check if Docker Compose is available
check_docker_compose() {
    print_info "Checking Docker Compose..."
    
    if ! command -v docker-compose &> /dev/null && ! docker compose version &> /dev/null; then
        print_error "Docker Compose is not available. Please install Docker Compose."
        exit 1
    fi
    
    print_success "Docker Compose is available"
}

# Create necessary directories
create_directories() {
    print_info "Creating necessary directories..."
    
    mkdir -p uploads logs ssl backup
    
    print_success "Directories created"
}

# Setup environment file
setup_env() {
    if [ ! -f .env ]; then
        print_info "Creating .env file from template..."
        cp .env.example .env
        print_warning "Please edit .env file with your configuration before starting services"
    else
        print_success ".env file already exists"
    fi
}

# Start services
start_services() {
    local env_file=${1:-""}
    
    print_info "Starting Hardware Management System..."
    
    if [ "$env_file" = "prod" ]; then
        print_info "Starting in PRODUCTION mode..."
        docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
    else
        print_info "Starting in DEVELOPMENT mode..."
        docker-compose up -d
    fi
    
    print_success "Services started successfully!"
}

# Wait for services to be healthy
wait_for_services() {
    print_info "Waiting for services to be ready..."
    
    # Wait for database
    local max_attempts=30
    local attempt=0
    
    while [ $attempt -lt $max_attempts ]; do
        if docker-compose exec -T postgres pg_isready -U admin -d hardware_mgmt &> /dev/null; then
            break
        fi
        
        attempt=$((attempt + 1))
        echo -n "."
        sleep 2
    done
    
    if [ $attempt -eq $max_attempts ]; then
        print_error "Database failed to start within expected time"
        exit 1
    fi
    
    echo
    print_success "Database is ready"
    
    # Wait for application
    attempt=0
    while [ $attempt -lt $max_attempts ]; do
        if curl -f http://localhost:5000/health &> /dev/null; then
            break
        fi
        
        attempt=$((attempt + 1))
        echo -n "."
        sleep 2
    done
    
    if [ $attempt -eq $max_attempts ]; then
        print_error "Application failed to start within expected time"
        exit 1
    fi
    
    echo
    print_success "Application is ready"
}

# Show service status
show_status() {
    print_info "Service Status:"
    docker-compose ps
    
    echo
    print_info "Access URLs:"
    echo "🌐 Web Interface: http://localhost"
    echo "🔧 Direct App: http://localhost:5000" 
    echo "❤️ Health Check: http://localhost/health"
}

# Show logs
show_logs() {
    local service=${1:-""}
    
    if [ -z "$service" ]; then
        print_info "Showing all logs (Ctrl+C to exit):"
        docker-compose logs -f
    else
        print_info "Showing logs for $service (Ctrl+C to exit):"
        docker-compose logs -f "$service"
    fi
}

# Stop services
stop_services() {
    print_info "Stopping Hardware Management System..."
    docker-compose down
    print_success "Services stopped"
}

# Clean up everything
cleanup() {
    print_warning "This will remove all containers, networks, and volumes!"
    read -p "Are you sure? (y/N): " -n 1 -r
    echo
    
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        print_info "Cleaning up all resources..."
        docker-compose down -v --remove-orphans
        docker system prune -f
        print_success "Cleanup completed"
    else
        print_info "Cleanup cancelled"
    fi
}

# Backup database
backup_database() {
    local backup_file="backup/hardware_mgmt_$(date +%Y%m%d_%H%M%S).sql"
    
    print_info "Creating database backup..."
    mkdir -p backup
    
    docker-compose exec -T postgres pg_dump -U admin hardware_mgmt > "$backup_file"
    
    print_success "Database backed up to: $backup_file"
}

# Restore database
restore_database() {
    local backup_file=$1
    
    if [ -z "$backup_file" ] || [ ! -f "$backup_file" ]; then
        print_error "Please provide a valid backup file path"
        exit 1
    fi
    
    print_warning "This will restore database from: $backup_file"
    read -p "Are you sure? (y/N): " -n 1 -r
    echo
    
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        print_info "Restoring database..."
        docker-compose exec -T postgres psql -U admin hardware_mgmt < "$backup_file"
        print_success "Database restored successfully"
    else
        print_info "Restore cancelled"
    fi
}

# Show help
show_help() {
    echo "Hardware Management System - Deployment Script"
    echo
    echo "Usage: $0 [COMMAND] [OPTIONS]"
    echo
    echo "Commands:"
    echo "  start [dev|prod]    Start the services (default: dev)"
    echo "  stop               Stop the services"
    echo "  restart [dev|prod] Restart the services"
    echo "  status             Show service status"
    echo "  logs [service]     Show logs (all services or specific service)"
    echo "  backup             Backup database"
    echo "  restore <file>     Restore database from backup file"
    echo "  cleanup            Remove all containers and volumes"
    echo "  help               Show this help message"
    echo
    echo "Examples:"
    echo "  $0 start           # Start in development mode"
    echo "  $0 start prod      # Start in production mode"
    echo "  $0 logs hardware-app # Show application logs"
    echo "  $0 backup          # Create database backup"
    echo "  $0 restore backup/hardware_mgmt_20231201_120000.sql"
}

# Main script logic
main() {
    local command=${1:-"help"}
    local option=${2:-""}
    
    case $command in
        "start")
            check_docker
            check_docker_compose
            create_directories
            setup_env
            start_services "$option"
            wait_for_services
            show_status
            ;;
        "stop")
            stop_services
            ;;
        "restart")
            stop_services
            sleep 2
            start_services "$option"
            wait_for_services
            show_status
            ;;
        "status")
            show_status
            ;;
        "logs")
            show_logs "$option"
            ;;
        "backup")
            backup_database
            ;;
        "restore")
            restore_database "$option"
            ;;
        "cleanup")
            cleanup
            ;;
        "help"|"--help"|"-h")
            show_help
            ;;
        *)
            print_error "Unknown command: $command"
            echo
            show_help
            exit 1
            ;;
    esac
}

# Run main function with all arguments
main "$@"