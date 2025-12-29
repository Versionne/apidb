# Processamento Assíncrono com Kafka

Este documento descreve a arquitetura de processamento assíncrono via Apache Kafka implementada no Verssione AI para transformação de OpenAPI specs grandes.

## Visão Geral

Para APIs com muitos endpoints (>10), o processamento assíncrono via Kafka oferece:

- **Escalabilidade**: Workers paralelos processam endpoints simultaneamente
- **Resiliência**: Retry automático em caso de falhas
- **Monitoramento**: Tracking de progresso dos jobs
- **Desacoplamento**: API responde imediatamente com job_id

## Arquitetura

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   API FastAPI   │────▶│  Kafka Topics   │────▶│    Workers      │
│                 │     │                 │     │                 │
│ - /async/import │     │ - endpoints     │     │ - endpoint      │
│ - /async/jobs   │     │ - results       │     │ - aggregator    │
│                 │     │ - transforms    │     │                 │
└─────────────────┘     └─────────────────┘     └─────────────────┘
                                                       │
                                                       ▼
                                               ┌─────────────────┐
                                               │     Qdrant      │
                                               │  (Vector Store) │
                                               └─────────────────┘
```

## Tópicos Kafka

| Tópico | Descrição | Producer | Consumer |
|--------|-----------|----------|----------|
| `openapi.endpoints.process` | Endpoints para processar | API | endpoint-worker |
| `openapi.endpoints.results` | Resultados de endpoints | endpoint-worker | aggregator-worker |
| `openapi.transformations` | Jobs de transformação | API | aggregator-worker |

## Workers

### 1. Endpoint Processor Worker

Consome mensagens do tópico `openapi.endpoints.process` e processa cada endpoint usando LLM.

```bash
# Executar manualmente
python -m app.workers.endpoint_processor_worker
```

**Funcionalidades:**
- Análise semântica de endpoints via LLM
- Detecção de paginação, sync incremental, PKs
- Retry automático com backoff exponencial
- Processamento paralelo controlado

### 2. Transformation Aggregator Worker

Consome resultados do tópico `openapi.endpoints.results` e agrega para gerar o YAML final.

```bash
# Executar manualmente
python -m app.workers.transformation_aggregator_worker
```

**Funcionalidades:**
- Agregação de endpoints processados
- Geração do CustomIntegrationSpec
- Conversão para YAML
- Salvamento no Qdrant
- Salvamento em arquivo (se configurado)

## API Endpoints

### POST /api/v1/async/import

Inicia transformação assíncrona.

```bash
curl -X POST http://localhost:8000/api/v1/async/import \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "openapi_spec": {...},
    "integration_name": "my-api",
    "display_name": "My API",
    "categories": ["erp"],
    "user_id": "org-123"
  }'
```

**Response:**
```json
{
  "success": true,
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "processing",
  "message": "Job iniciado. 50 endpoints serão processados.",
  "endpoints_count": 50
}
```

### GET /api/v1/async/jobs/{job_id}

Consulta status do job.

```bash
curl http://localhost:8000/api/v1/async/jobs/550e8400-e29b-41d4-a716-446655440000 \
  -H "Authorization: Bearer $TOKEN"
```

### GET /api/v1/async/status

Verifica status do Kafka.

```bash
curl http://localhost:8000/api/v1/async/status \
  -H "Authorization: Bearer $TOKEN"
```

## Configuração

### Variáveis de Ambiente

```bash
# Habilitar/desabilitar
KAFKA_ENABLED=true

# Servidores Kafka
KAFKA_BOOTSTRAP_SERVERS=kafka:9092

# Tópicos
KAFKA_TOPIC_ENDPOINTS=openapi.endpoints.process
KAFKA_TOPIC_RESULTS=openapi.endpoints.results
KAFKA_TOPIC_TRANSFORMATIONS=openapi.transformations

# Consumer
KAFKA_CONSUMER_GROUP=verssione-ai-workers
KAFKA_AUTO_OFFSET_RESET=earliest

# Producer
KAFKA_PRODUCER_ACKS=all
KAFKA_PRODUCER_RETRIES=3

# Worker
WORKER_CONCURRENCY=5
WORKER_BATCH_SIZE=10
WORKER_BATCH_TIMEOUT_MS=5000
WORKER_REPLICAS=2
```

## Docker Compose

O `docker-compose.yml` inclui:

- **zookeeper**: Coordenação do Kafka
- **kafka**: Broker de mensagens
- **worker-endpoint-processor**: Workers de processamento (2 réplicas)
- **worker-aggregator**: Worker de agregação

### Iniciar Stack Completa

```bash
# Subir todos os serviços
docker compose up -d

# Verificar logs dos workers
docker compose logs -f worker-endpoint-processor
docker compose logs -f worker-aggregator

# Escalar workers
docker compose up -d --scale worker-endpoint-processor=4
```

## Fluxo de Processamento

1. **Request Recebido**
   - API recebe OpenAPI spec
   - Verifica se deve usar async (>10 endpoints ou `force_async=true`)

2. **Job Criado**
   - Gera job_id único
   - Envia `TransformationJobMessage` para tópico de transformações
   - Envia `EndpointProcessingMessage` para cada endpoint

3. **Processamento de Endpoints**
   - Worker consome mensagens do tópico
   - Processa endpoint com LLM
   - Envia resultado para tópico de resultados

4. **Agregação**
   - Aggregator recebe job e resultados
   - Quando todos endpoints processados:
     - Gera CustomIntegrationSpec
     - Converte para YAML
     - Salva no Qdrant
     - Salva arquivo (se configurado)

5. **Conclusão**
   - Publica `TransformationResultMessage`
   - Job marcado como completo

## Schemas de Mensagens

### EndpointProcessingMessage

```python
{
    "message_id": "uuid",
    "job_id": "uuid",
    "path": "/users",
    "method": "get",
    "operation": {...},
    "context_data": {...},
    "retry_count": 0,
    "max_retries": 3,
    "priority": 5
}
```

### EndpointResultMessage

```python
{
    "message_id": "uuid",
    "original_message_id": "uuid",
    "job_id": "uuid",
    "path": "/users",
    "method": "get",
    "status": "completed",
    "endpoint_sync_data": {...},
    "processing_time_ms": 1500
}
```

### TransformationJobMessage

```python
{
    "job_id": "uuid",
    "openapi_spec": {...},
    "integration_name": "my-api",
    "display_name": "My API",
    "categories": ["erp"],
    "user_id": "org-123",
    "total_endpoints": 50,
    "status": "pending"
}
```

## Monitoramento

### Métricas Importantes

- Mensagens pendentes por tópico
- Taxa de processamento (msgs/s)
- Latência de processamento
- Taxa de erros/retries
- Jobs completos vs falhos

### Health Checks

```bash
# Kafka broker
kafka-broker-api-versions --bootstrap-server localhost:29092

# Listar tópicos
kafka-topics --bootstrap-server localhost:29092 --list

# Consumir mensagens (debug)
kafka-console-consumer --bootstrap-server localhost:29092 \
  --topic openapi.endpoints.process --from-beginning
```

## Modo Síncrono vs Assíncrono

| Característica | Síncrono | Assíncrono (Kafka) |
|---------------|----------|-------------------|
| Endpoints | < 10 | >= 10 |
| Tempo resposta | Aguarda conclusão | Imediato (job_id) |
| Escalabilidade | Limitada | Alta |
| Retry | Manual | Automático |
| Monitoramento | Logs | Jobs + Tópicos |

## Troubleshooting

### Workers não processam mensagens

1. Verificar se Kafka está healthy:
   ```bash
   docker compose ps kafka
   ```

2. Verificar logs do worker:
   ```bash
   docker compose logs worker-endpoint-processor
   ```

3. Verificar tópicos:
   ```bash
   docker exec kafka kafka-topics --bootstrap-server localhost:9092 --list
   ```

### Jobs travados

1. Verificar mensagens pendentes:
   ```bash
   docker exec kafka kafka-consumer-groups --bootstrap-server localhost:9092 \
     --describe --group verssione-ai-workers
   ```

2. Resetar offset do consumer (cuidado em produção):
   ```bash
   docker exec kafka kafka-consumer-groups --bootstrap-server localhost:9092 \
     --group verssione-ai-workers --reset-offsets --to-earliest --execute --all-topics
   ```

### Alta latência

1. Aumentar workers:
   ```bash
   docker compose up -d --scale worker-endpoint-processor=4
   ```

2. Aumentar concorrência:
   ```bash
   WORKER_CONCURRENCY=10 docker compose up -d worker-endpoint-processor
   ```

