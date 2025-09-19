# Hardware Management System

A modern, containerized microservice for managing hardware inventory with a clean web interface, built with Flask, PostgreSQL, and Docker/Podman.

## Features

- 🔍 **Advanced Search & Filtering**: Multi-criteria filtering with pagination
- 📊 **Interactive Dashboard**: Real-time statistics with clickable filters
- 📋 **Bulk Operations**: Import/export hardware data via Excel
- 📱 **Responsive Design**: Mobile-friendly interface
- 🐳 **Containerized**: Docker and Podman ready with microservice architecture
- � **Rootless Support**: Full Podman rootless container support
- �🔄 **Health Monitoring**: Built-in health checks and logging
- 🚀 **Production Ready**: Nginx reverse proxy with rate limiting

## Container Runtime Support

This system supports both **Docker** and **Podman** container runtimes:

- **Docker**: Traditional containerization with daemon
- **Podman**: Rootless, daemonless alternative with enhanced security

The system automatically detects your container runtime and adapts accordingly.

## Architecture

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│    Nginx    │────│ Flask App   │────│ PostgreSQL  │
│ (Proxy/LB)  │    │(Hardware    │    │ (Database)  │
│   Port 80   │    │ Service)    │    │  Port 5432  │
└─────────────┘    │ Port 5000   │    └─────────────┘
                   └─────────────┘
```

## Quick Start

### Option 1: Auto-Detection (Recommended)

The system automatically detects Docker or Podman and uses appropriate commands:

```bash
# Using Makefile (auto-detects container runtime)
make start              # Development mode
make start-prod         # Production mode
make status             # Check status
make logs              # View logs

# Using deployment script (Docker)
./deploy.sh start

# Using Podman-specific script
./deploy-podman.sh start
```

### Option 2: Docker Compose

#### Prerequisites

- Docker Desktop (4.0+)
- Docker Compose (2.0+)
- 4GB RAM minimum
- 2GB free disk space

#### Setup Steps

```bash
# Clone and setup
git clone <your-repo-url>
cd hardware-management
cp .env.example .env

# Start services
docker-compose up -d

# Check status
docker-compose ps

# Access application
open http://localhost
```

### Option 3: Podman Compose

#### Prerequisites

- Podman (4.0+)
- podman-compose or Podman compose plugin
- 4GB RAM minimum
- 2GB free disk space

#### Setup Steps

```bash
# Clone and setup
git clone <your-repo-url>
cd hardware-management
cp .env.example .env

# Start with Podman
./deploy-podman.sh start

# Or use podman-compose directly
podman-compose -f podman-compose.yml up -d

# Check status
./deploy-podman.sh status

# Access application
open http://localhost
```

## Container Runtime Comparison

| Feature | Docker | Podman |
|---------|--------|--------|
| **Daemon** | Required | Daemonless |
| **Root Access** | Typically required | Rootless supported |
| **Security** | Good | Enhanced (rootless) |
| **Systemd Integration** | Limited | Native |
| **Docker Compatibility** | Native | High |
| **Resource Usage** | Higher | Lower |
| **Production Ready** | ✅ | ✅ |

## Development Setup

### Local Development (without containers)

#### Prerequisites

- Python 3.12+
- PostgreSQL 15+
- pip

#### Setup Steps

```bash
# 1. Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
# or
.venv\Scripts\activate     # Windows

# 2. Install dependencies
pip install -r requirements.txt

# 3. Setup PostgreSQL database
# Create database 'hardware_mgmt' with user 'admin'
createdb hardware_mgmt
psql hardware_mgmt -f init.sql

# 4. Set environment variables
export DATABASE_URL="postgresql://admin:password@localhost:5432/hardware_mgmt"
export FLASK_ENV=development
export FLASK_DEBUG=1

# 5. Run application
python app.py
```

## Podman-Specific Features

### Rootless Containers

Podman runs containers without requiring root privileges:

```bash
# Check if running rootless
podman info --format json | grep rootless

# Enable lingering for auto-start
loginctl enable-linger $(whoami)
```

### Systemd Integration

Generate systemd service files for auto-start:

```bash
# Generate and enable systemd service
./deploy-podman.sh systemd

# Manual systemd operations
systemctl --user start hardware-mgmt
systemctl --user enable hardware-mgmt
systemctl --user status hardware-mgmt
```

### SELinux Support

For systems with SELinux enabled:

```bash
# Set proper SELinux contexts
sudo setsebool -P container_manage_cgroup on
chcon -R -t container_file_t uploads/ logs/ ssl/ backup/
```

### Resource Management

Podman provides better resource isolation:

```bash
# Monitor resource usage
podman stats

# Set resource limits
podman run --memory=512m --cpus=1.0 <image>
```

## Management Commands

### Deployment Scripts

#### Universal Deployment Script (`./deploy.sh`)
```bash
./deploy.sh start [dev|prod]    # Start services with Docker
./deploy.sh stop                # Stop services
./deploy.sh status              # Show status
./deploy.sh logs [service]      # View logs
./deploy.sh backup              # Create database backup
./deploy.sh restore <file>      # Restore from backup
./deploy.sh cleanup             # Remove containers/volumes
```

#### Podman-Specific Script (`./deploy-podman.sh`)
```bash
./deploy-podman.sh start [dev|prod]  # Start with Podman
./deploy-podman.sh stop              # Stop services
./deploy-podman.sh status            # Show detailed Podman status
./deploy-podman.sh logs [service]    # View logs
./deploy-podman.sh systemd           # Generate systemd services
./deploy-podman.sh backup            # Create database backup
./deploy-podman.sh cleanup           # Remove all resources
```

### Makefile Commands

The Makefile automatically detects your container runtime:

```bash
make help                 # Show all commands with runtime detection
make start               # Start development (auto-detects Docker/Podman)
make start-prod         # Start production
make stop               # Stop all services
make status             # Show service status
make logs               # Follow all logs
make logs-app           # Follow application logs only
make backup             # Create database backup
make restore            # Restore from latest backup
make clean              # Clean up containers
make health             # Check application health

# Podman-specific commands
make podman-start       # Force Podman usage
make podman-systemd     # Generate systemd services
```

### Container Runtime Detection

The system automatically detects and uses the appropriate container runtime:

```bash
# Check detected runtime
make help
# Output shows: "Container Runtime: podman" or "Container Runtime: docker"

# Force specific runtime
CONTAINER_RUNTIME=podman make start
CONTAINER_RUNTIME=docker make start
```

## Verification & Testing

### Docker Verification
```bash
# Run comprehensive verification
python verify_setup.py

# Manual health check
curl http://localhost/health
```

### Podman Verification
```bash
# Run Podman-specific verification
python verify_podman_setup.py

# Check rootless operation
podman info | grep -i rootless

# Verify SELinux contexts (if applicable)
ls -Z uploads/ logs/ ssl/ backup/
```

### Test Checklist

Both verification scripts test:

- ✅ Container runtime installation
- ✅ Compose tool availability
- ✅ Container status and health
- ✅ Database connectivity
- ✅ Web interface accessibility
- ✅ API endpoint functionality
- ✅ CRUD operations
- ✅ Security configurations (Podman)
- ✅ Systemd integration (Podman)

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql://admin:password@postgres:5432/hardware_mgmt` | PostgreSQL connection string |
| `FLASK_ENV` | `production` | Flask environment (development/production) |
| `FLASK_DEBUG` | `0` | Enable Flask debug mode |
| `FLASK_APP` | `app.py` | Flask application entry point |

### Service Configurations

#### PostgreSQL Database
- **Image**: postgres:15-alpine
- **Port**: 5432
- **Data**: Persisted in volume `postgres_data`
- **Init**: Runs `init.sql` on first startup
- **Security**: User isolation, connection limits

#### Hardware Application
- **Build**: From Dockerfile (Docker) or Dockerfile.podman (Podman)
- **Port**: 5000
- **Dependencies**: PostgreSQL
- **Health**: HTTP health check on `/health`
- **Security**: Non-root user, read-only filesystem (Podman)

#### Nginx Reverse Proxy
- **Image**: nginx:alpine
- **Ports**: 80, 443
- **Config**: Custom `nginx.conf`
- **Features**: Rate limiting, compression, security headers
- **Security**: Minimal privileges, read-only configuration

## Database Schema

### Hardware Table
```sql
- id (SERIAL PRIMARY KEY)
- name (VARCHAR(255) NOT NULL)
- status (VARCHAR(50) DEFAULT 'Available')
- owner (VARCHAR(255))
- used_by (VARCHAR(255))
- resources (JSONB DEFAULT '{}')
- comments (TEXT)
- user_comments (TEXT)
- created_at (TIMESTAMP)
- updated_at (TIMESTAMP)
```

### Config Files Table
```sql
- id (SERIAL PRIMARY KEY)
- hardware_id (INTEGER REFERENCES hardware(id))
- filename (VARCHAR(255))
- file_path (VARCHAR(500))
- file_size (INTEGER)
- uploaded_at (TIMESTAMP)
```

## Usage Examples

### Import Hardware Data

1. Navigate to web interface
2. Click "Import" button
3. Upload Excel file with columns:
   - Name (required)
   - Status (Available/In Use/Not Usable)
   - Owner
   - Used By
   - Resources (JSON format)
   - Comments

### Filter Hardware

- **Status Filter**: Click on dashboard statistics
- **Text Search**: Use search box for name/owner/resources
- **Multiple Filters**: Combine status, owner, and text filters
- **Clear Filters**: Click "Clear All" or remove individual filter tags

### Pagination

- **Items per page**: 10, 20, 50, or 100
- **Navigation**: First, Previous, Next, Last buttons
- **Page numbers**: Smart pagination with ellipsis
- **Filter integration**: Pagination resets when filters change

## Production Deployment

### Docker Production
```bash
# Using deployment script
./deploy.sh start prod

# Using docker-compose directly
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d

# Using Makefile
make start-prod
```

### Podman Production
```bash
# Using Podman script
./deploy-podman.sh start prod

# Using podman-compose directly
podman-compose -f podman-compose.yml -f podman-compose.prod.yml up -d

# With systemd integration
./deploy-podman.sh systemd
systemctl --user start hardware-mgmt
```

### Container Orchestration

#### Docker Swarm
```bash
# Initialize swarm
docker swarm init

# Deploy stack
docker stack deploy -c docker-compose.yml hardware

# Check services
docker service ls
```

#### Podman with systemd
```bash
# Generate systemd units
podman generate systemd --new --files --name hardware-mgmt-app

# Enable and start
systemctl --user enable container-hardware-mgmt-app.service
systemctl --user start container-hardware-mgmt-app.service
```

#### Kubernetes Support
```yaml
# Example deployment (adapt as needed)
apiVersion: apps/v1
kind: Deployment
metadata:
  name: hardware-mgmt
spec:
  replicas: 2
  selector:
    matchLabels:
      app: hardware-mgmt
  template:
    metadata:
      labels:
        app: hardware-mgmt
    spec:
      containers:
      - name: hardware-app
        image: hardware-mgmt:latest
        ports:
        - containerPort: 5000
```

## API Endpoints

### Core Hardware API
```
GET    /api/hardware              # List all hardware
GET    /api/hardware/search       # Search with pagination
POST   /api/hardware              # Create hardware
PUT    /api/hardware/{id}         # Update hardware
DELETE /api/hardware/{id}         # Delete hardware
```

### Bulk Operations
```
POST   /api/hardware/import       # Import from Excel
GET    /api/hardware/export       # Export to Excel
POST   /bulk_acquire              # Bulk assign hardware
POST   /api/hardware/bulk_release # Bulk release hardware
```

### System
```
GET    /health                    # Health check
GET    /                          # Web interface
```

## Monitoring & Maintenance

### Health Checks
- **Application**: GET /health
- **Database**: Automatic connection testing
- **Docker**: Built-in health checks

### Logs
```bash
# Application logs
docker-compose logs -f hardware-app

# Database logs
docker-compose logs -f postgres

# Nginx logs
docker-compose logs -f nginx
```

### Backup & Restore
```bash
# Backup database
docker-compose exec postgres pg_dump -U admin hardware_mgmt > backup.sql

# Restore database
docker-compose exec -T postgres psql -U admin hardware_mgmt < backup.sql
```

### Scaling
```bash
# Scale application horizontally
docker-compose up -d --scale hardware-app=3

# Update nginx upstream accordingly
```

## Security Considerations

### Production Security
- Change default passwords
- Use environment variables for secrets
- Enable SSL/TLS termination
- Configure firewall rules
- Regular security updates

### Rate Limiting (Nginx)
- API endpoints: 10 requests/second
- Upload endpoints: 1 request/second
- Configurable burst limits

### Headers
- X-Content-Type-Options: nosniff
- X-Frame-Options: DENY
- X-XSS-Protection: enabled
- Content Security Policy (configure as needed)

## Troubleshooting

### Common Issues

#### Database Connection Failed
```bash
# Check PostgreSQL status
docker-compose logs postgres
docker-compose exec postgres pg_isready -U admin -d hardware_mgmt
```

#### Application Won't Start
```bash
# Check application logs
docker-compose logs hardware-app

# Verify database initialization
docker-compose exec postgres psql -U admin -d hardware_mgmt -c "\dt"
```

#### Port Already in Use
```bash
# Check what's using the port
lsof -i :5000
netstat -tulpn | grep :5000

# Modify port in docker-compose.yml
```

### Performance Tuning

#### Database
- Adjust `shared_buffers` and `effective_cache_size`
- Monitor query performance with `EXPLAIN ANALYZE`
- Consider connection pooling for high load

#### Application
- Increase Gunicorn workers: `--workers 8`
- Tune worker timeout: `--timeout 120`
- Monitor memory usage and adjust

#### Nginx
- Adjust `worker_connections`
- Fine-tune rate limiting
- Configure caching for static assets

## Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push branch (`git push origin feature/amazing-feature`)
5. Open Pull Request

## License

This project is licensed under the MIT License - see LICENSE file for details.

## Support

- 📧 Email: [your-email@domain.com]
- 🐛 Issues: [GitHub Issues](link-to-issues)
- 📖 Docs: [Documentation](link-to-docs)
- 💬 Chat: [Discord/Slack](link-to-chat)

---

**Hardware Management System** - Streamlined hardware inventory management for modern teams.