"""
Kafka Module

Módulo para integração com Apache Kafka para processamento assíncrono
de transformações OpenAPI.
"""
from app.kafka.producer import KafkaProducerService, get_kafka_producer
from app.kafka.consumer import KafkaConsumerService
from app.kafka.schemas import (
    EndpointProcessingMessage,
    EndpointResultMessage,
    TransformationJobMessage,
    TransformationResultMessage,
    MessageStatus
)

__all__ = [
    "KafkaProducerService",
    "get_kafka_producer",
    "KafkaConsumerService",
    "EndpointProcessingMessage",
    "EndpointResultMessage",
    "TransformationJobMessage",
    "TransformationResultMessage",
    "MessageStatus"
]

