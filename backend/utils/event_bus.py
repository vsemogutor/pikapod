import asyncio
import json
import time
import threading
import sys
from typing import Any, Callable, Dict, List, Optional, Set
from dataclasses import dataclass, asdict
from enum import Enum
import redis.asyncio as redis
import redis as redis_sync
from loguru import logger
from backend.config import settings

STREAM_KEY = "event_bus_stream"


class EventBusMode(Enum):
    PUBLISHER = "publisher"
    SUBSCRIBER = "subscriber"
    BOTH = "both"


@dataclass
class EventMessage:
    topic: str
    payload: Dict[str, Any]
    timestamp: float
    sender_id: str


class EventBus:
    def __init__(self, mode: EventBusMode = EventBusMode.BOTH):
        self.mode = mode
        self.redis_url = settings.REDIS_URL
        self.stream_key = STREAM_KEY
        
        self.redis_client: Optional[redis.Redis] = None
        self.subscribers: Dict[str, Set[Callable]] = {}
        self.running = False
        self.subscriber_task: Optional[asyncio.Task] = None
        self.sender_id = f"event_bus_{int(time.time())}_{id(self)}"
        
    async def start(self):
        if self.running:
            return

        try:
            self.redis_client = redis.from_url(self.redis_url)
            
            # Test connection
            await self.redis_client.ping()
            logger.info(f"EventBus connected to Redis at {self.redis_url}")
            
            # For real-time only delivery, we use simple xread without consumer groups
            if self.mode in [EventBusMode.SUBSCRIBER, EventBusMode.BOTH]:
                self.subscriber_task = asyncio.create_task(self._subscriber_loop())
                
            self.running = True
            logger.info("EventBus started successfully")
            
        except Exception as e:
            logger.error(f"Error starting EventBus: {e}")
            raise
        
    async def stop(self):
        if not self.running:
            return
            
        try:
            self.running = False
            
            if self.subscriber_task and not self.subscriber_task.done():
                try:
                    self.subscriber_task.cancel()
                    # Wait for the task to be cancelled, but don't wait too long
                    await asyncio.wait_for(self.subscriber_task, timeout=2.0)
                except asyncio.TimeoutError:
                    logger.warning("Subscriber task did not cancel within timeout")
                except asyncio.CancelledError:
                    pass
                except Exception as e:
                    logger.warning(f"Error cancelling subscriber task: {e}")
                    
            if self.redis_client:
                try:
                    await self.redis_client.close()
                except Exception as e:
                    logger.warning(f"Error closing Redis client: {e}")
                
            logger.info("EventBus stopped")
        except Exception as e:
            logger.error(f"Error stopping EventBus: {e}")
            # Don't raise to avoid cascading failures
        
    def subscribe(self, topic: str, callback: Callable):
        if topic not in self.subscribers:
            self.subscribers[topic] = set()
        self.subscribers[topic].add(callback)
        
    def unsubscribe(self, topic: str, callback: Callable):
        if topic in self.subscribers:
            self.subscribers[topic].discard(callback)
            if not self.subscribers[topic]:
                del self.subscribers[topic]
                
    async def publish(self, topic: str, payload: Dict[str, Any]):
        if not self.running or not self.redis_client:
            logger.warning(f"Cannot publish to {topic}: EventBus not running or no Redis connection")
            return
            
        message = EventMessage(
            topic=topic,
            payload=payload,
            timestamp=time.time(),
            sender_id=self.sender_id
        )
        
        try:
            message_data = asdict(message)
            message_data['payload'] = json.dumps(payload)
            
            await self.redis_client.xadd(
                self.stream_key,
                message_data
            )
            logger.debug(f"Published message to topic {topic}")
        except Exception as e:
            logger.error(f"Failed to publish message to {topic}: {e}")
    
    def publish_sync(self, topic: str, payload: Dict[str, Any]):
        """Synchronous version of publish() - for use in sync contexts like Flask routes"""
        try:
            # Use sync Redis client directly - much simpler!
            redis_client = redis_sync.from_url(self.redis_url)
            
            message = EventMessage(
                topic=topic,
                payload=payload,
                timestamp=time.time(),
                sender_id=self.sender_id
            )
            
            message_data = asdict(message)
            message_data['payload'] = json.dumps(payload)
            
            # Direct Redis operation - no event loop needed!
            redis_client.xadd(self.stream_key, message_data)
            logger.debug(f"Published message to topic {topic} (sync)")
            
        except Exception as e:
            logger.error(f"Error in synchronous publish: {e}")
            raise

    async def _subscriber_loop(self):
        # Start reading from the current time (new messages only)
        last_id = "$"  # "$" means only new messages from now on
        
        while self.running and self.redis_client:
            try:
                # Read only new messages from the stream
                messages = await self.redis_client.xread(
                    {self.stream_key: last_id},
                    count=10,
                    block=1000  # 1 second timeout
                )
                
                for stream_name, stream_messages in messages:
                    for message_id, message_data in stream_messages:
                        try:
                            # Update last_id to continue from this point
                            last_id = message_id
                            
                            # Parse the message
                            topic = message_data.get(b'topic', b'').decode('utf-8')
                            payload_str = message_data.get(b'payload', b'{}').decode('utf-8')
                            timestamp = float(message_data.get(b'timestamp', b'0').decode('utf-8'))
                            sender_id = message_data.get(b'sender_id', b'').decode('utf-8')
                            
                            payload = json.loads(payload_str)
                            
                            message = EventMessage(
                                topic=topic,
                                payload=payload,
                                timestamp=timestamp,
                                sender_id=sender_id
                            )
                            
                            # Deliver to subscribers
                            if message.topic in self.subscribers:
                                for callback in self.subscribers[message.topic]:
                                    try:
                                        if asyncio.iscoroutinefunction(callback):
                                            await callback(message)
                                        else:
                                            callback(message)
                                    except Exception as e:
                                        logger.error(f"Error in event callback for {message.topic}: {e}")
                            
                        except Exception as e:
                            logger.error(f"Error processing message {message_id}: {e}")
                            
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in subscriber loop: {e}")
                await asyncio.sleep(1)


class EventBusManager:
    _instance: Optional['EventBusManager'] = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        # Only initialize once for the singleton instance
        if not hasattr(self, 'event_bus'):
            self.event_bus = EventBus()
            self.event_bus_thread: Optional[threading.Thread] = None
            self.event_loop: Optional[asyncio.AbstractEventLoop] = None
            self.start_mode: Optional[EventBusMode] = None
            
    async def start(self, mode: EventBusMode = EventBusMode.BOTH):
        self.start_mode = mode
        await self.event_bus.start()
        
    async def stop(self):
        try:
            # Stop the event bus itself
            await self.event_bus.stop()
            
            # If started in background thread, also stop the thread
            if self.start_mode and self.event_bus_thread and self.event_bus_thread.is_alive():
                if self.event_loop and not self.event_loop.is_closed():
                    try:
                        # Use call_soon_threadsafe to stop the loop from the current thread
                        self.event_loop.call_soon_threadsafe(self.event_loop.stop)
                    except Exception as e:
                        logger.warning(f"Could not stop event loop cleanly: {e}")
                
                self.event_bus_thread.join(timeout=5)
                self.event_bus_thread = None
                self.event_loop = None
                logger.info("Event bus background thread stopped")
            
            self.start_mode = None
            logger.info("EventBusManager stopped")
            
        except Exception as e:
            logger.error(f"Error stopping EventBusManager: {e}")
            # Don't raise the exception to avoid cascading failures
        
    def subscribe(self, topic: str, callback: Callable):
        self.event_bus.subscribe(topic, callback)
        
    def unsubscribe(self, topic: str, callback: Callable):
        self.event_bus.unsubscribe(topic, callback)
        
    async def publish(self, topic: str, payload: Dict[str, Any]):
        await self.event_bus.publish(topic, payload)
    
    def start_in_separate_thread(self, mode: EventBusMode = EventBusMode.BOTH):
        if self.event_bus_thread is not None and self.event_bus_thread.is_alive():
            return
        
        self.start_mode = mode
        self.event_bus_thread = threading.Thread(target=self._run_background, args=(mode,), daemon=True)
        self.event_bus_thread.start()
        logger.info("Event bus background thread started")
    
    def _run_background(self, mode: EventBusMode):
        self.event_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.event_loop)
        
        async def run_event_bus():
            try:
                await self.start(mode)
                
                while self.event_bus and self.event_bus.running:
                    await asyncio.sleep(1)
            except Exception as e:
                logger.error(f"Error in event bus background thread: {e}")
            finally:
                try:
                    await self.stop()
                except Exception as e:
                    logger.error(f"Error stopping event bus in background thread: {e}")
        
        try:
            self.event_loop.run_until_complete(run_event_bus())
        except Exception as e:
            logger.error(f"Error in event bus background thread: {e}")
        finally:
            try:
                if self.event_loop and not self.event_loop.is_closed():
                    # Cancel any remaining tasks
                    pending = asyncio.all_tasks(self.event_loop)
                    for task in pending:
                        task.cancel()
                    
                    # Run until all tasks are cancelled
                    if pending:
                        self.event_loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
                    
                    self.event_loop.close()
            except Exception as e:
                logger.error(f"Error cleaning up event loop: {e}")
    
    def is_running(self) -> bool:
        """Check if the event bus is running based on the start mode"""
        # If started in background thread, check if thread is alive
        if self.start_mode and self.event_bus_thread:
            return self.event_bus_thread.is_alive()
        
        # If started directly, check if event bus is running
        return self.event_bus.running
    
    def stop_sync(self):
        """Synchronous wrapper for stop() - for backward compatibility"""
        try:
            # Create a new event loop for this thread if needed
            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
            
            # Run the async stop method
            loop.run_until_complete(self.stop())
            
        except Exception as e:
            logger.error(f"Error in synchronous stop: {e}")
            raise

    def publish_sync(self, topic: str, payload: Dict[str, Any]):
        try:
            # Start event bus if not running
            if not self.is_running():
                self.start_in_separate_thread()
            
            # Delegate to the event bus
            self.event_bus.publish_sync(topic, payload)
            
        except Exception as e:
            logger.error(f"Error in synchronous publish: {e}")
            raise


# Global instance for easy access
event_bus_manager = EventBusManager() 