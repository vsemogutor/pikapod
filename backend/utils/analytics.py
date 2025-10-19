from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from enum import Enum
import json
import time
from datetime import datetime
from loguru import logger
from ..config import settings


class EventType(Enum):
    """Standard event types for analytics tracking."""
    PAGE_VIEW = "page_view"
    BUTTON_CLICK = "button_click"
    FORM_SUBMIT = "form_submit"
    VIDEO_PLAY = "video_play"
    VIDEO_PAUSE = "video_pause"
    VIDEO_COMPLETE = "video_complete"
    AUDIO_PLAY = "audio_play"
    AUDIO_PAUSE = "audio_pause"
    AUDIO_COMPLETE = "audio_complete"
    STREAM_START = "stream_start"
    STREAM_END = "stream_end"
    SHOW_GENERATED = "show_generated"
    SHOW_PUBLISHED = "show_published"
    USER_LOGIN = "user_login"
    USER_LOGOUT = "user_logout"
    ERROR_OCCURRED = "error_occurred"
    CUSTOM = "custom"


class AnalyticsProvider(ABC):
    
    @abstractmethod
    def initialize(self, config: Dict[str, Any]) -> bool:
        pass
    
    @abstractmethod
    def track_event(self, event_name: str, properties: Optional[Dict[str, Any]] = None, user_id: Optional[str] = None) -> bool:
        pass
    
    @abstractmethod
    def track_page_view(self, page_name: str, properties: Optional[Dict[str, Any]] = None, user_id: Optional[str] = None) -> bool:
        pass
    
    @abstractmethod
    def identify_user(self, user_id: str, properties: Optional[Dict[str, Any]] = None) -> bool:
        pass
    
    @abstractmethod
    def set_user_properties(self, user_id: str, properties: Dict[str, Any]) -> bool:
        pass
    
    @abstractmethod
    def flush(self) -> bool:
        pass


class GoogleAnalyticsProvider(AnalyticsProvider):
    
    def __init__(self):
        self.measurement_id: Optional[str] = None
        self.api_secret: Optional[str] = None
        self.client_id: Optional[str] = None
        self.is_initialized = False
        self.base_url = "https://www.google-analytics.com/mp/collect"
        self.debug_url = "https://www.google-analytics.com/debug/mp/collect"
        
    def initialize(self, config: Dict[str, Any]) -> bool:
        try:
            self.measurement_id = config.get("measurement_id")
            self.api_secret = config.get("api_secret")
            self.client_id = config.get("client_id")
            
            if not all([self.measurement_id, self.api_secret]):
                logger.error("Google Analytics: Missing required configuration (measurement_id, api_secret)")
                return False
                
            self.is_initialized = True
            logger.info(f"Google Analytics initialized with measurement ID: {self.measurement_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to initialize Google Analytics: {e}")
            return False
    
    def track_event(self, event_name: str, properties: Optional[Dict[str, Any]] = None, user_id: Optional[str] = None) -> bool:
        if not self.is_initialized:
            logger.warning("Google Analytics not initialized")
            return False
            
        try:
            import requests
            
            payload = {
                "client_id": user_id or self.client_id or "anonymous",
                "events": [{
                    "name": event_name,
                    "params": properties or {}
                }]
            }
            
            url = f"{self.base_url}?measurement_id={self.measurement_id}&api_secret={self.api_secret}"
            
            response = requests.post(url, json=payload, timeout=5)
            
            if response.status_code == 204:
                logger.debug(f"Google Analytics event tracked: {event_name}")
                return True
            else:
                logger.warning(f"Google Analytics event failed: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"Failed to track Google Analytics event: {e}")
            return False
    
    def track_page_view(self, page_name: str, properties: Optional[Dict[str, Any]] = None, user_id: Optional[str] = None) -> bool:
        page_properties = {
            "page_title": page_name,
            "page_location": f"https://ai-radio.com/{page_name.lower().replace(' ', '-')}",
            **(properties or {})
        }
        return self.track_event("page_view", page_properties, user_id)
    
    def identify_user(self, user_id: str, properties: Optional[Dict[str, Any]] = None) -> bool:
        if properties:
            return self.set_user_properties(user_id, properties)
        return True
    
    def set_user_properties(self, user_id: str, properties: Dict[str, Any]) -> bool:
        return self.track_event("user_properties", {"user_properties": properties}, user_id)
    
    def flush(self) -> bool:
        return True


class ConsoleAnalyticsProvider(AnalyticsProvider):
    """Console-based analytics provider for development and debugging."""
    
    def __init__(self):
        self.is_initialized = False
        self.events_buffer: List[Dict[str, Any]] = []
        
    def initialize(self, config: Dict[str, Any]) -> bool:
        self.is_initialized = True
        logger.info("Console Analytics initialized")
        return True
    
    def track_event(self, event_name: str, properties: Optional[Dict[str, Any]] = None, user_id: Optional[str] = None) -> bool:
        if not self.is_initialized:
            return False
            
        event_data = {
            "timestamp": datetime.now().isoformat(),
            "event": event_name,
            "user_id": user_id or "anonymous",
            "properties": properties or {}
        }
        
        self.events_buffer.append(event_data)
        logger.info(f"ANALYTICS EVENT: {json.dumps(event_data, indent=2)}")
        return True
    
    def track_page_view(self, page_name: str, properties: Optional[Dict[str, Any]] = None, user_id: Optional[str] = None) -> bool:
        page_properties = {
            "page_name": page_name,
            **(properties or {})
        }
        return self.track_event("page_view", page_properties, user_id)
    
    def identify_user(self, user_id: str, properties: Optional[Dict[str, Any]] = None) -> bool:
        return self.track_event("user_identified", properties, user_id)
    
    def set_user_properties(self, user_id: str, properties: Dict[str, Any]) -> bool:
        return self.track_event("user_properties_set", properties, user_id)
    
    def flush(self) -> bool:
        if self.events_buffer:
            logger.info(f"Flushed {len(self.events_buffer)} events from console analytics buffer")
            self.events_buffer.clear()
        return True


class AnalyticsManager:
    
    def __init__(self):
        self.providers: List[AnalyticsProvider] = []
        self.is_initialized = False
        self.default_user_id: Optional[str] = None
        
    def add_provider(self, provider: AnalyticsProvider, config: Dict[str, Any]) -> bool:
        if provider.initialize(config):
            self.providers.append(provider)
            logger.info(f"Added analytics provider: {provider.__class__.__name__}")
            return True
        return False
    
    def initialize(self, config: Dict[str, Any]) -> bool:
        try:
            if config.get("google_analytics", {}).get("enabled", False):
                ga_provider = GoogleAnalyticsProvider()
                if self.add_provider(ga_provider, config["google_analytics"]):
                    logger.info("Google Analytics provider added successfully")
            
            if settings.DEBUG or config.get("console_analytics", {}).get("enabled", False):
                console_provider = ConsoleAnalyticsProvider()
                if self.add_provider(console_provider, config.get("console_analytics", {})):
                    logger.info("Console Analytics provider added successfully")
            
            self.is_initialized = len(self.providers) > 0
            return self.is_initialized
            
        except Exception as e:
            logger.error(f"Failed to initialize analytics: {e}")
            return False
    
    def track_event(self, event_name: str, properties: Optional[Dict[str, Any]] = None, user_id: Optional[str] = None) -> bool:
        if not self.is_initialized:
            logger.warning("Analytics not initialized")
            return False
            
        user_id = user_id or self.default_user_id
        success_count = 0
        
        for provider in self.providers:
            try:
                if provider.track_event(event_name, properties, user_id):
                    success_count += 1
            except Exception as e:
                logger.error(f"Provider {provider.__class__.__name__} failed to track event: {e}")
        
        return success_count > 0
    
    def track_page_view(self, page_name: str, properties: Optional[Dict[str, Any]] = None, user_id: Optional[str] = None) -> bool:
        return self.track_event("page_view", {"page_name": page_name, **(properties or {})}, user_id)
    
    def track_standard_event(self, event_type: EventType, properties: Optional[Dict[str, Any]] = None, user_id: Optional[str] = None) -> bool:
        return self.track_event(event_type.value, properties, user_id)
    
    def identify_user(self, user_id: str, properties: Optional[Dict[str, Any]] = None) -> bool:
        self.default_user_id = user_id
        success_count = 0
        
        for provider in self.providers:
            try:
                if provider.identify_user(user_id, properties):
                    success_count += 1
            except Exception as e:
                logger.error(f"Provider {provider.__class__.__name__} failed to identify user: {e}")
        
        return success_count > 0
    
    def set_user_properties(self, user_id: str, properties: Dict[str, Any]) -> bool:
        success_count = 0
        
        for provider in self.providers:
            try:
                if provider.set_user_properties(user_id, properties):
                    success_count += 1
            except Exception as e:
                logger.error(f"Provider {provider.__class__.__name__} failed to set user properties: {e}")
        
        return success_count > 0
    
    def flush(self) -> bool:
        success_count = 0
        
        for provider in self.providers:
            try:
                if provider.flush():
                    success_count += 1
            except Exception as e:
                logger.error(f"Provider {provider.__class__.__name__} failed to flush: {e}")
        
        return success_count > 0
    
    def get_provider_count(self) -> int:
        return len(self.providers)


analytics = AnalyticsManager()

def initialize_analytics(config: Optional[Dict[str, Any]] = None) -> bool:
    if config is None:
        config = {
            "google_analytics": {
                "enabled": bool(getattr(settings, "GOOGLE_ANALYTICS_MEASUREMENT_ID", None)),
                "measurement_id": getattr(settings, "GOOGLE_ANALYTICS_MEASUREMENT_ID", ""),
                "api_secret": getattr(settings, "GOOGLE_ANALYTICS_API_SECRET", ""),
                "client_id": getattr(settings, "GOOGLE_ANALYTICS_CLIENT_ID", "")
            },
            "console_analytics": {
                "enabled": settings.DEBUG
            }
        }
    
    return analytics.initialize(config)

def track_event(event_name: str, properties: Optional[Dict[str, Any]] = None, user_id: Optional[str] = None) -> bool:
    return analytics.track_event(event_name, properties, user_id)

def track_page_view(page_name: str, properties: Optional[Dict[str, Any]] = None, user_id: Optional[str] = None) -> bool:
    return analytics.track_page_view(page_name, properties, user_id)

def track_standard_event(event_type: EventType, properties: Optional[Dict[str, Any]] = None, user_id: Optional[str] = None) -> bool:
    return analytics.track_standard_event(event_type, properties, user_id)

def identify_user(user_id: str, properties: Optional[Dict[str, Any]] = None) -> bool:
    return analytics.identify_user(user_id, properties)

def set_user_properties(user_id: str, properties: Dict[str, Any]) -> bool:
    return analytics.set_user_properties(user_id, properties)

def flush_analytics() -> bool:
    return analytics.flush() 