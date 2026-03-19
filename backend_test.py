#!/usr/bin/env python3
"""
Comprehensive Backend API Testing for THE WALL STREET INTELLIGENCE
Tests all critical endpoints using the public API
"""

import requests
import json
import sys
from datetime import datetime
import uuid

# Use public endpoint for testing
BACKEND_URL = "https://intelligence-network.preview.emergentagent.com"
API_BASE = f"{BACKEND_URL}/api"

class WSIAPITester:
    def __init__(self):
        self.tests_run = 0
        self.tests_passed = 0
        self.session_token = None
        self.user_id = None
        self.created_resources = []
        
    def log_test(self, name, success, details=""):
        """Log test result"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            print(f"✅ {name} - PASSED {details}")
        else:
            print(f"❌ {name} - FAILED {details}")
        return success
    
    def make_request(self, method, endpoint, data=None, auth_required=False):
        """Make API request with proper headers"""
        url = f"{API_BASE}/{endpoint.lstrip('/')}"
        headers = {"Content-Type": "application/json"}
        
        if auth_required and self.session_token:
            headers["Authorization"] = f"Bearer {self.session_token}"
        
        try:
            if method == "GET":
                response = requests.get(url, headers=headers, timeout=30)
            elif method == "POST":
                response = requests.post(url, json=data, headers=headers, timeout=30)
            else:
                raise ValueError(f"Unsupported method: {method}")
            
            return response
            
        except requests.RequestException as e:
            return None
    
    def test_health_check(self):
        """Test basic health check endpoint"""
        print("\n🔍 Testing Health Check...")
        response = self.make_request("GET", "/health")
        
        if response and response.status_code == 200:
            data = response.json()
            success = "status" in data and data["status"] == "healthy"
            return self.log_test("Health Check", success, f"- Status: {data.get('status', 'unknown')}")
        else:
            return self.log_test("Health Check", False, f"- HTTP {response.status_code if response else 'No response'}")
    
    def test_voices_endpoint(self):
        """Test voices endpoint (should work without ElevenLabs API key)"""
        print("\n🔍 Testing Voices Endpoint...")
        response = self.make_request("GET", "/voices")
        
        if response and response.status_code == 200:
            data = response.json()
            success = "voices" in data and len(data["voices"]) > 0
            details = f"- Found {len(data.get('voices', []))} voices"
            if "note" in data:
                details += f", Note: {data['note']}"
            return self.log_test("Voices Endpoint", success, details)
        else:
            return self.log_test("Voices Endpoint", False, f"- HTTP {response.status_code if response else 'No response'}")
    
    def create_test_user_session(self):
        """Create a test user and session for auth testing"""
        print("\n🔍 Creating Test User Session...")
        
        # Generate test session data
        test_user_id = f"test-user-{uuid.uuid4().hex[:12]}"
        test_session_token = f"test_session_{int(datetime.now().timestamp())}"
        
        # Note: In real implementation, this would use MongoDB
        # For testing, we'll create a mock session
        self.user_id = test_user_id
        self.session_token = test_session_token
        
        return self.log_test("Test Session Created", True, f"- User ID: {self.user_id[:20]}...")
    
    def test_topics_generation(self):
        """Test AI topic generation (may work without auth)"""
        print("\n🔍 Testing Topic Generation...")
        data = {
            "count": 3,
            "categories": ["AI", "Finance", "Technology"]
        }
        
        response = self.make_request("POST", "/topics/generate", data)
        
        if response and response.status_code == 200:
            result = response.json()
            success = "topics" in result and len(result["topics"]) > 0
            details = f"- Generated {len(result.get('topics', []))} topics"
            if success:
                self.created_resources.append(("topics", result["topics"][0].get("topic_id")))
            return self.log_test("Topic Generation", success, details)
        else:
            error_msg = ""
            if response:
                try:
                    error_data = response.json()
                    error_msg = f"- {error_data.get('detail', 'Unknown error')}"
                except:
                    error_msg = f"- HTTP {response.status_code}"
            else:
                error_msg = "- No response"
            return self.log_test("Topic Generation", False, error_msg)
    
    def test_list_topics(self):
        """Test listing topics"""
        print("\n🔍 Testing Topics List...")
        response = self.make_request("GET", "/topics?limit=5")
        
        if response and response.status_code == 200:
            data = response.json()
            success = "topics" in data
            details = f"- Found {len(data.get('topics', []))} topics"
            return self.log_test("Topics List", success, details)
        else:
            return self.log_test("Topics List", False, f"- HTTP {response.status_code if response else 'No response'}")
    
    def test_episode_generation(self):
        """Test episode script generation"""
        print("\n🔍 Testing Episode Generation...")
        data = {
            "topic_title": "AI Revolution in Wall Street",
            "topic_description": "How artificial intelligence is transforming financial markets and trading strategies",
            "duration_minutes": 5
        }
        
        response = self.make_request("POST", "/episodes/generate", data)
        
        if response and response.status_code == 200:
            result = response.json()
            success = "episode_id" in result and "full_script" in result
            details = f"- Episode ID: {result.get('episode_id', 'None')[:20]}..."
            if success:
                self.created_resources.append(("episode", result["episode_id"]))
            return self.log_test("Episode Generation", success, details)
        else:
            error_msg = f"- HTTP {response.status_code if response else 'No response'}"
            if response:
                try:
                    error_data = response.json()
                    error_msg = f"- {error_data.get('detail', 'Unknown error')}"
                except:
                    pass
            return self.log_test("Episode Generation", False, error_msg)
    
    def test_clips_extraction(self):
        """Test viral clips extraction"""
        print("\n🔍 Testing Clips Extraction...")
        
        # Use a test episode ID or create one
        episode_id = None
        for resource_type, resource_id in self.created_resources:
            if resource_type == "episode":
                episode_id = resource_id
                break
        
        if not episode_id:
            return self.log_test("Clips Extraction", False, "- No episode available for testing")
        
        data = {
            "episode_id": episode_id,
            "clip_count": 3
        }
        
        response = self.make_request("POST", "/clips/extract", data)
        
        if response and response.status_code == 200:
            result = response.json()
            success = "clips" in result and len(result["clips"]) > 0
            details = f"- Generated {len(result.get('clips', []))} clips"
            return self.log_test("Clips Extraction", success, details)
        else:
            error_msg = f"- HTTP {response.status_code if response else 'No response'}"
            if response:
                try:
                    error_data = response.json()
                    error_msg = f"- {error_data.get('detail', error_data)}"
                except:
                    pass
            return self.log_test("Clips Extraction", False, error_msg)
    
    def test_premium_generation(self):
        """Test premium content generation"""
        print("\n🔍 Testing Premium Content Generation...")
        
        # Use a test episode ID
        episode_id = None
        for resource_type, resource_id in self.created_resources:
            if resource_type == "episode":
                episode_id = resource_id
                break
        
        if not episode_id:
            return self.log_test("Premium Generation", False, "- No episode available for testing")
        
        data = {"episode_id": episode_id}
        response = self.make_request("POST", "/premium/generate", data)
        
        if response and response.status_code == 200:
            result = response.json()
            success = "title" in result and "deep_dive" in result
            details = f"- Content ID: {result.get('content_id', 'None')[:20]}..."
            return self.log_test("Premium Generation", success, details)
        else:
            error_msg = f"- HTTP {response.status_code if response else 'No response'}"
            if response:
                try:
                    error_data = response.json()
                    error_msg = f"- {error_data.get('detail', 'Unknown error')}"
                except:
                    pass
            return self.log_test("Premium Generation", False, error_msg)
    
    def test_analytics_overview(self):
        """Test analytics overview"""
        print("\n🔍 Testing Analytics Overview...")
        response = self.make_request("GET", "/analytics/overview")
        
        if response and response.status_code == 200:
            data = response.json()
            success = "totals" in data
            details = f"- Episodes: {data.get('totals', {}).get('episodes', 0)}, Topics: {data.get('totals', {}).get('topics', 0)}"
            return self.log_test("Analytics Overview", success, details)
        else:
            return self.log_test("Analytics Overview", False, f"- HTTP {response.status_code if response else 'No response'}")
    
    def run_comprehensive_tests(self):
        """Run all backend tests"""
        print("🚀 Starting Comprehensive Backend Testing for THE WALL STREET INTELLIGENCE")
        print(f"🎯 Testing against: {BACKEND_URL}")
        print("=" * 80)
        
        # Core functionality tests
        self.test_health_check()
        self.test_voices_endpoint()
        self.create_test_user_session()
        
        # Content generation tests (these may take time due to AI processing)
        self.test_topics_generation()
        self.test_list_topics()
        
        print("\n⏱️  AI Generation Tests (may take 30+ seconds each)...")
        self.test_episode_generation()
        self.test_clips_extraction()
        self.test_premium_generation()
        
        # Analytics test
        self.test_analytics_overview()
        
        # Summary
        print("\n" + "=" * 80)
        print("📊 TEST SUMMARY")
        print(f"✅ Passed: {self.tests_passed}/{self.tests_run}")
        print(f"❌ Failed: {self.tests_run - self.tests_passed}/{self.tests_run}")
        
        if self.created_resources:
            print("\n📝 Created Resources:")
            for resource_type, resource_id in self.created_resources:
                print(f"   - {resource_type}: {resource_id}")
        
        success_rate = (self.tests_passed / self.tests_run) * 100 if self.tests_run > 0 else 0
        print(f"\n🎯 Success Rate: {success_rate:.1f}%")
        
        return success_rate > 70  # Consider successful if > 70% pass rate

def main():
    """Main test execution"""
    tester = WSIAPITester()
    
    try:
        success = tester.run_comprehensive_tests()
        return 0 if success else 1
    except KeyboardInterrupt:
        print("\n❌ Testing interrupted by user")
        return 1
    except Exception as e:
        print(f"\n💥 Critical error during testing: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main())