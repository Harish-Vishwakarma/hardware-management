#!/bin/bash

# Hardware Management System Podman Deployment Script
# This script helps you deploy the Hardware Management System using Podman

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

# Check if Podman is installed and running
check_podman() {
    print_info "Checking Podman installation..."
    
    if ! command -v podman &> /dev/null; then
        print_error "Podman is not installed. Please install Podman first."
        echo "Install instructions: https://podman.io/getting-started/installation"
        exit 1
    fi
    
    if ! podman info &> /dev/null; then
        print_error "Podman is not properly configured or running."
        echo "Try running: podman system reset"
        exit 1
    fi
    
    print_success "Podman is installed and running"
}

# Check if podman-compose is available
check_podman_compose() {
    print_info "Checking podman-compose..."
    
    if command -v podman-compose &> /dev/null; then
        print_success "podman-compose is available"
        return 0
    fi
    
    print_warning "podman-compose not found, using 'podman compose' plugin"
    if ! podman compose version &> /dev/null; then
        print_error "Neither podman-compose nor 'podman compose' plugin is available."
        echo "Install podman-compose: pip install podman-compose"
        echo "Or enable compose plugin for Podman 4.0+"
        exit 1
    fi
    
    print_success "Podman compose plugin is available"
}

# Determine compose command
get_compose_cmd() {
    if command -v podman-compose &> /dev/null; then
        echo "podman-compose"
    else
        echo "podman compose"
    fi
}

# Create necessary directories with proper permissions for Podman
create_directories() {
    print_info "Creating necessary directories..."
    
    mkdir -p uploads logs ssl backup
    
    # Set appropriate permissions for rootless Podman
    chmod 755 uploads logs ssl backup
    
    # Create SELinux context if available
    if command -v semanage &> /dev/null; then
        print_info "Setting SELinux contexts..."
        chcon -R -t container_file_t uploads logs ssl backup 2>/dev/null || true
    fi
    
    print_success "Directories created with proper permissions"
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

# Enable lingering for rootless containers (systemd)
enable_lingering() {
    if command -v loginctl &> /dev/null; then
        print_info "Enabling lingering for rootless containers..."
        loginctl enable-linger $(whoami) 2>/dev/null || print_warning "Could not enable lingering"
    fi
}

# Start services
start_services() {
    local env_file=${1:-""}
    local compose_cmd=$(get_compose_cmd)
    
    print_info "Starting Hardware Management System with Podman..."
    
    if [ "$env_file" = "prod" ]; then
        print_info "Starting in PRODUCTION mode..."
        $compose_cmd -f podman-compose.yml -f podman-compose.prod.yml up -d
    else
        print_info "Starting in DEVELOPMENT mode..."
        $compose_cmd -f podman-compose.yml up -d
    fi
    
    print_success "Services started successfully!"
}

# Wait for services to be healthy
wait_for_services() {
    local compose_cmd=$(get_compose_cmd)
    print_info "Waiting for services to be ready..."
    
    # Wait for database
    local max_attempts=30
    local attempt=0
    
    while [ $attempt -lt $max_attempts ]; do
        if $compose_cmd -f podman-compose.yml exec -T postgres pg_isready -U admin -d hardware_mgmt &> /dev/null; then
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
    local compose_cmd=$(get_compose_cmd)
    print_info "Service Status:"
    $compose_cmd -f podman-compose.yml ps
    
    echo
    print_info "Podman container status:"
    podman ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
    
    echo
    print_info "Access URLs:"
    echo "🌐 Web Interface: http://localhost"
    echo "🔧 Direct App: http://localhost:5000" 
    echo "❤️ Health Check: http://localhost/health"
}

# Show logs
show_logs() {
    local service=${1:-""}
    local compose_cmd=$(get_compose_cmd)
    
    if [ -z "$service" ]; then
        print_info "Showing all logs (Ctrl+C to exit):"
        $compose_cmd -f podman-compose.yml logs -f
    else
        print_info "Showing logs for $service (Ctrl+C to exit):"
        $compose_cmd -f podman-compose.yml logs -f "$service"
    fi
}

# Stop services
stop_services() {
    local compose_cmd=$(get_compose_cmd)
    print_info "Stopping Hardware Management System..."
    $compose_cmd -f podman-compose.yml down
    print_success "Services stopped"
}

# Clean up everything
cleanup() {
    local compose_cmd=$(get_compose_cmd)
    print_warning "This will remove all containers, networks, and volumes!"
    read -p "Are you sure? (y/N): " -n 1 -r
    echo
    
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        print_info "Cleaning up all resources..."
        $compose_cmd -f podman-compose.yml down -v --remove-orphans
        podman system prune -f
        print_success "Cleanup completed"
    else
        print_info "Cleanup cancelled"
    fi
}

# Backup database
backup_database() {
    local compose_cmd=$(get_compose_cmd)
    local backup_file="backup/hardware_mgmt_$(date +%Y%m%d_%H%M%S).sql"
    
    print_info "Creating database backup..."
    mkdir -p backup
    
    $compose_cmd -f podman-compose.yml exec -T postgres pg_dump -U admin hardware_mgmt > "$backup_file"
    
    print_success "Database backed up to: $backup_file"
}

# Restore database
restore_database() {
    local compose_cmd=$(get_compose_cmd)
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
        $compose_cmd -f podman-compose.yml exec -T postgres psql -U admin hardware_mgmt < "$backup_file"
        print_success "Database restored successfully"
    else
        print_info "Restore cancelled"
    fi
}

# Generate systemd service files for auto-start
generate_systemd() {
    print_info "Generating systemd service files for auto-start..."
    
    local user_dir="$HOME/.config/systemd/user"
    mkdir -p "$user_dir"
    
    # Generate systemd service
    cat > "$user_dir/hardware-mgmt.service" << EOF
[Unit]
Description=Hardware Management System
Requires=network.target
After=network.target

[Service]
Type=forking
RemainAfterExit=yes
WorkingDirectory=$(pwd)
ExecStart=$(pwd)/deploy-podman.sh start
ExecStop=$(pwd)/deploy-podman.sh stop
TimeoutStartSec=180

[Install]
WantedBy=default.target
EOF

    # Enable and start the service
    systemctl --user daemon-reload
    systemctl --user enable hardware-mgmt.service
    
    print_success "Systemd service created and enabled"
    print_info "Use 'systemctl --user start hardware-mgmt' to start at boot"
}

# Show help
show_help() {
    echo "Hardware Management System - Podman Deployment Script"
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
    echo "  systemd            Generate systemd service files"
    echo "  help               Show this help message"
    echo
    echo "Podman-specific features:"
    echo "  - Rootless containers"
    echo "  - SELinux support"
    echo "  - Systemd integration"
    echo "  - Enhanced security"
    echo
    echo "Examples:"
    echo "  $0 start           # Start in development mode"
    echo "  $0 start prod      # Start in production mode"
    echo "  $0 logs hardware-app # Show application logs"
    echo "  $0 systemd         # Create systemd service"
}

# Main script logic
main() {
    local command=${1:-"help"}
    local option=${2:-""}
    
    case $command in
        "start")
            check_podman
            check_podman_compose
            create_directories
            setup_env
            enable_lingering
            start_services "$option"
            wait_for_services
            show_status
            ;;
        "stop")
            check_podman_compose
            stop_services
            ;;
        "restart")
            check_podman_compose
            stop_services
            sleep 2
            start_services "$option"
            wait_for_services
            show_status
            ;;
        "status")
            check_podman_compose
            show_status
            ;;
        "logs")
            check_podman_compose
            show_logs "$option"
            ;;
        "backup")
            check_podman_compose
            backup_database
            ;;
        "restore")
            check_podman_compose
            restore_database "$option"
            ;;
        "cleanup")
            check_podman_compose
            cleanup
            ;;
        "systemd")
            generate_systemd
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