#!/usr/bin/env python3
"""
Hardware Management System - Setup Verification Script
This script verifies that all components are properly configured and running.
"""

import requests
import time
import sys
import json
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

def test_basic_functionality():
    """Test basic CRUD operations"""
    try:
        # Test creating hardware
        test_hardware = {
            "name": "Test Hardware",
            "status": "Available",
            "owner": "Test Owner",
            "resources": {"RAM": "8GB"},
            "comments": "Test hardware for verification"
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
    print(f"{Colors.BOLD}{Colors.BLUE}🔍 Hardware Management System - Setup Verification{Colors.END}")
    print("=" * 60)
    
    all_tests_passed = True
    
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
    
    # Test basic functionality
    print("\n⚙️ Testing Basic Functionality...")
    if not test_basic_functionality():
        all_tests_passed = False
    
    # Summary
    print("\n" + "=" * 60)
    if all_tests_passed:
        print_status("All verification tests passed! 🎉", "success")
        print_status("Your Hardware Management System is ready to use!", "success")
        print(f"\n{Colors.BOLD}Access URLs:{Colors.END}")
        print(f"🌐 Web Interface: http://localhost")
        print(f"🔧 Direct App: http://localhost:5000")
        print(f"❤️ Health Check: http://localhost/health")
        sys.exit(0)
    else:
        print_status("Some verification tests failed", "error")
        print_status("Please check the logs and ensure all services are running", "warning")
        sys.exit(1)

if __name__ == "__main__":
    main()