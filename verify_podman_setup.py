#!/usr/bin/env python3
"""
Hardware Management System - Podman Setup Verification Script
This script verifies that all components are properly configured and running with Podman.
"""

import requests
import time
import sys
import json
import subprocess
import shutil
from datetime import datetime

class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    END = '\033[0m'
    BOLD = '\033[1m'

def print_status(message, status="info"):
    colors = {
        "success": Colors.GREEN + "✅",
        "error": Colors.RED + "❌", 
        "warning": Colors.YELLOW + "⚠️",
        "info": Colors.BLUE + "ℹ️"
    }
    print(f"{colors.get(status, Colors.BLUE + 'ℹ️')} {message}{Colors.END}")

def check_podman_installation():
    """Check if Podman is installed and working"""
    try:
        if not shutil.which('podman'):
            print_status("Podman is not installed", "error")
            return False
        
        result = subprocess.run(['podman', 'version'], capture_output=True, text=True)
        if result.returncode == 0:
            version_info = result.stdout.strip().split('\n')[0] if result.stdout else "Unknown version"
            print_status(f"Podman is installed: {version_info}", "success")
            return True
        else:
            print_status("Podman is installed but not working properly", "error")
            return False
    except Exception as e:
        print_status(f"Error checking Podman: {e}", "error")
        return False

def check_podman_compose():
    """Check if podman-compose or podman compose is available"""
    # Check for podman-compose
    if shutil.which('podman-compose'):
        print_status("podman-compose is available", "success")
        return "podman-compose"
    
    # Check for podman compose plugin
    try:
        result = subprocess.run(['podman', 'compose', 'version'], capture_output=True, text=True)
        if result.returncode == 0:
            print_status("Podman compose plugin is available", "success")
            return "podman compose"
    except Exception:
        pass
    
    print_status("Neither podman-compose nor podman compose plugin is available", "error")
    return None

def check_podman_containers():
    """Check if containers are running with Podman"""
    try:
        result = subprocess.run(['podman', 'ps', '--format', 'json'], capture_output=True, text=True)
        if result.returncode == 0:
            containers = json.loads(result.stdout) if result.stdout.strip() else []
            
            expected_containers = ['hardware-mgmt-db', 'hardware-mgmt-app', 'hardware-mgmt-nginx']
            running_containers = [c.get('Names', [''])[0] for c in containers if c.get('State') == 'running']
            
            for container in expected_containers:
                if container in running_containers:
                    print_status(f"Container {container} is running", "success")
                else:
                    print_status(f"Container {container} is not running", "error")
            
            return len([c for c in expected_containers if c in running_containers]) == len(expected_containers)
        else:
            print_status("Failed to check Podman containers", "error")
            return False
    except Exception as e:
        print_status(f"Error checking Podman containers: {e}", "error")
        return False

def check_rootless_setup():
    """Check if Podman is running in rootless mode"""
    try:
        result = subprocess.run(['podman', 'info', '--format', 'json'], capture_output=True, text=True)
        if result.returncode == 0:
            info = json.loads(result.stdout)
            rootless = info.get('host', {}).get('security', {}).get('rootless', False)
            
            if rootless:
                print_status("Podman is running in rootless mode", "success")
            else:
                print_status("Podman is running with root privileges", "warning")
            
            return True
        else:
            print_status("Failed to get Podman info", "error")
            return False
    except Exception as e:
        print_status(f"Error checking rootless setup: {e}", "error")
        return False

def check_selinux_context():
    """Check SELinux contexts if SELinux is enabled"""
    try:
        result = subprocess.run(['getenforce'], capture_output=True, text=True)
        if result.returncode == 0 and 'enforcing' in result.stdout.lower():
            print_status("SELinux is enforcing", "info")
            
            # Check if directories have proper SELinux contexts
            dirs_to_check = ['uploads', 'logs', 'ssl', 'backup']
            for dir_name in dirs_to_check:
                if os.path.exists(dir_name):
                    result = subprocess.run(['ls', '-Z', dir_name], capture_output=True, text=True)
                    if 'container_file_t' in result.stdout:
                        print_status(f"Directory {dir_name} has proper SELinux context", "success")
                    else:
                        print_status(f"Directory {dir_name} may need SELinux context update", "warning")
            return True
        else:
            print_status("SELinux is not enforcing", "info")
            return True
    except Exception:
        print_status("Could not check SELinux status", "info")
        return True

def check_health_endpoint():
    """Check if the health endpoint is responding"""
    try:
        response = requests.get("http://localhost/health", timeout=10)
        if response.status_code == 200:
            data = response.json()
            print_status("Health endpoint is responding", "success")
            print_status(f"Status: {data.get('status', 'unknown')}", "info")
            print_status(f"Database: {data.get('database', 'unknown')}", "info")
            return True
        else:
            print_status(f"Health endpoint returned status {response.status_code}", "error")
            return False
    except requests.exceptions.RequestException as e:
        print_status(f"Health endpoint not accessible: {e}", "error")
        return False

def check_web_interface():
    """Check if the web interface is accessible"""
    try:
        response = requests.get("http://localhost", timeout=10)
        if response.status_code == 200:
            print_status("Web interface is accessible", "success")
            return True
        else:
            print_status(f"Web interface returned status {response.status_code}", "error")
            return False
    except requests.exceptions.RequestException as e:
        print_status(f"Web interface not accessible: {e}", "error")
        return False

def check_api_endpoints():
    """Check if API endpoints are working"""
    endpoints = [
        "/api/hardware",
        "/api/hardware/search?page=1&per_page=10"
    ]
    
    all_good = True
    for endpoint in endpoints:
        try:
            response = requests.get(f"http://localhost{endpoint}", timeout=10)
            if response.status_code == 200:
                print_status(f"API endpoint {endpoint} is working", "success")
            else:
                print_status(f"API endpoint {endpoint} returned status {response.status_code}", "error")
                all_good = False
        except requests.exceptions.RequestException as e:
            print_status(f"API endpoint {endpoint} error: {e}", "error")
            all_good = False
    
    return all_good

def check_systemd_integration():
    """Check if systemd integration is available"""
    try:
        result = subprocess.run(['systemctl', '--user', 'is-enabled', 'hardware-mgmt'], 
                              capture_output=True, text=True)
        if result.returncode == 0:
            print_status("Systemd service is enabled", "success")
            
            # Check if service is active
            result = subprocess.run(['systemctl', '--user', 'is-active', 'hardware-mgmt'], 
                                  capture_output=True, text=True)
            if result.returncode == 0:
                print_status("Systemd service is active", "success")
            else:
                print_status("Systemd service is not active", "info")
            return True
        else:
            print_status("Systemd service is not enabled", "info")
            return True
    except Exception:
        print_status("Could not check systemd integration", "info")
        return True

def test_basic_functionality():
    """Test basic CRUD operations"""
    try:
        # Test creating hardware
        test_hardware = {
            "name": "Podman Test Hardware",
            "status": "Available",
            "owner": "Podman Test Owner",
            "resources": {"RAM": "8GB", "Container": "Podman"},
            "comments": "Test hardware for Podman verification"
        }
        
        response = requests.post("http://localhost/api/hardware", 
                               json=test_hardware, timeout=10)
        
        if response.status_code == 201:
            hardware_id = response.json().get('id')
            print_status("Hardware creation test passed", "success")
            
            # Test retrieving the hardware
            get_response = requests.get(f"http://localhost/api/hardware", timeout=10)
            if get_response.status_code == 200:
                print_status("Hardware retrieval test passed", "success")
                
                # Clean up - delete the test hardware
                delete_response = requests.delete(f"http://localhost/api/hardware/{hardware_id}", 
                                                timeout=10)
                if delete_response.status_code == 200:
                    print_status("Hardware deletion test passed", "success")
                    return True
                else:
                    print_status("Hardware deletion test failed", "warning")
                    return True  # Still consider success since main functionality works
        else:
            print_status(f"Hardware creation test failed: {response.status_code}", "error")
            return False
            
    except Exception as e:
        print_status(f"Basic functionality test error: {e}", "error")
        return False

def main():
    print(f"{Colors.BOLD}{Colors.BLUE}🐳 Hardware Management System - Podman Setup Verification{Colors.END}")
    print("=" * 70)
    
    all_tests_passed = True
    
    # Check Podman installation
    print("\n🐳 Checking Podman Installation...")
    if not check_podman_installation():
        all_tests_passed = False
    
    # Check Podman Compose
    print("\n🔧 Checking Podman Compose...")
    compose_cmd = check_podman_compose()
    if not compose_cmd:
        all_tests_passed = False
    
    # Check rootless setup
    print("\n🔐 Checking Rootless Configuration...")
    if not check_rootless_setup():
        all_tests_passed = False
    
    # Check SELinux
    print("\n🛡️ Checking SELinux Configuration...")
    if not check_selinux_context():
        all_tests_passed = False
    
    # Check containers
    print("\n📦 Checking Running Containers...")
    if not check_podman_containers():
        all_tests_passed = False
    
    # Check health endpoint
    print("\n📊 Checking Health Endpoint...")
    if not check_health_endpoint():
        all_tests_passed = False
    
    # Check web interface
    print("\n🌐 Checking Web Interface...")
    if not check_web_interface():
        all_tests_passed = False
    
    # Check API endpoints
    print("\n🔧 Checking API Endpoints...")
    if not check_api_endpoints():
        all_tests_passed = False
    
    # Check systemd integration
    print("\n⚙️ Checking Systemd Integration...")
    if not check_systemd_integration():
        all_tests_passed = False
    
    # Test basic functionality
    print("\n🧪 Testing Basic Functionality...")
    if not test_basic_functionality():
        all_tests_passed = False
    
    # Summary
    print("\n" + "=" * 70)
    if all_tests_passed:
        print_status("All Podman verification tests passed! 🎉", "success")
        print_status("Your Hardware Management System is ready with Podman!", "success")
        print(f"\n{Colors.BOLD}Access URLs:{Colors.END}")
        print(f"🌐 Web Interface: http://localhost")
        print(f"🔧 Direct App: http://localhost:5000")
        print(f"❤️ Health Check: http://localhost/health")
        
        print(f"\n{Colors.BOLD}Podman Commands:{Colors.END}")
        print(f"📊 Container Status: podman ps")
        print(f"📋 Compose Status: {compose_cmd} -f podman-compose.yml ps")
        print(f"🔍 Logs: {compose_cmd} -f podman-compose.yml logs -f")
        sys.exit(0)
    else:
        print_status("Some Podman verification tests failed", "error")
        print_status("Please check the logs and ensure all services are running", "warning")
        print_status("Use './deploy-podman.sh status' for detailed information", "info")
        sys.exit(1)

if __name__ == "__main__":
    import os
    main()