# Roteiro de demonstração — Entrega 3 de ID II

Responsável por todos os passos: **Rhudson Douglas Mota Sampaio**, matrícula **860221**, PUC Minas. Prazo oficial: 17/12/2026. A ordem segue os 12 passos do roteiro do professor; este documento não comprova apresentação ou submissão.

## Preparação — fora do tempo da apresentação

Terminal 1, na raiz do repositório:

```bash
make subir-id3
make testar-id3
make batch-id3
make integrar-id3
make interfaces
```

Use as credenciais locais do `.env` no Airflow. Abra previamente o diagrama, portal, Kafka UI, Filer, Mongo Express e DAG. Deixe o Terminal 2 na raiz para as injeções. Não execute testes ou reinícios durante a apresentação. O painel atualiza a cada 5 s; a latência varia com a carga do host.

## Sequência do professor

| # | Passo | Comando ou tela | O que mostrar e resultado esperado | Quem conduz |
| --- | --- | --- | --- | --- |
| 1 | Arquitetura integrada | `README e diagrama docs/diagramas/entrega-3.svg` | Mostrar as fontes, Bronze/Silver, consultas Spark, alertas, PTAX e portal. Distinguir batch histórico, streaming e custos complementares. | Rhudson |
| 2 | Ambiente previamente iniciado | `docker compose -f docker-compose.yml -f infra/compose.id3.yaml --profile id --profile id3 ps` | Mostrar Kafka, MongoDB, SeaweedFS, Spark, Airflow, streaming-id3, simulador-id3 e portal. A inicialização ocorre antes do tempo da apresentação. | Rhudson |
| 3 | Simulador e anomalias | `make demo-id3; logs de simulador-id3` | Sete máquinas, três fábricas, quatro sensores; rodada a cada 5 s. Explicar semente, volume, intervalo e taxa em configs/streaming-industrial-v1.json e no CLI. | Rhudson |
| 4 | Bronze particionada | `http://localhost:8888/buckets/acmetech-lake/bronze/industrial/streaming/v1/` | Abrir ano/mês/dia e comparar com bronze-amostra.json. Mostrar bytes originais, chave, partição, offset e ingresso LogAppendTime, preservando também rejeitados e duplicados. | Rhudson |
| 5 | Catálogo MongoDB | `http://localhost:8081 → acmetech → industrial_maquinas` | Consultar {"maquina_id":"M-01"}. Mostrar sensores incorporados e temperatura entre 20 e 140 °C. Distinguir o snapshot industrial do catálogo legado de três máquinas. | Rhudson |
| 6 | DAG batch Bronze → Silver → Gold | `http://localhost:8084 → acmetech_industrial_id3 → Graph` | Mostrar bronze, silver, gold, validar e ptax em success. Conferir batch-idempotencia.json: duas execuções com os mesmos objetos; retries e schedule manual no código da DAG. | Rhudson |
| 7 | Custos e capacidade | `http://localhost:8083/#industria` | Exibir os sete recursos, custos e capacidade por fábrica. Explicar que os parâmetros são sintéticos e a Gold v1 não foi alterada pelo enriquecimento PTAX. | Rhudson |
| 8 | Kafka e janela temporal | `Kafka UI → acmetech.industrial.telemetria.v1 → Messages; portal → Monitoramento Industrial` | Mostrar maquina_id na chave e evento UTC. Filtrar fábrica/máquina/sensor; janela de 1 min exibe quantidade, média e máximo sem esperar o fechamento. Watermark: 2 min. | Rhudson |
| 9 | Anomalia ao vivo → alerta | `Terminal 2: make anomalia-id3; portal → M-01 → S-01-TEMP` | Copiar evento_id retornado. A temperatura 211 °C excede 140 °C; localizar o mesmo ID no alerta após o próximo microlote. Mostrar ingresso, emissão e latência. O detector não consulta o gabarito. | Rhudson |
| 10 | PTAX e falha da API | `make atualizar-cambio-id3; make falha-api-id3` | Mostrar USD/BRL venda, fonte, referência e publicação até o corte de 05/12. Ver o efeito no material de M-01. Na falha controlada, mostrar cache_fallback e novas leituras continuando; sem cache, indisponivel, sem inventar taxa. | Rhudson |
| 11 | Qualidade bloqueando inválido | `make qualidade-id3; make demo-id3` | O comando envia temperatura textual. Mostrar rejeitado com motivo temp_c:value_error e quarentena, sem confundir esse registro com anomalia física. Conferir recebidos = aceitos + rejeitados + duplicados. | Rhudson |
| 12 | Limitações e próximos passos | `docs/entregas/entrega-3/resumo.md` | Registrar host único, estado local, deduplicação lógica sem transação distribuída, limites da avaliação sintética e dependência da rede na consulta real. Relatório, roteiro e tag `entrega-3` prontos; apresentação, vídeo e Canvas pendentes. | Rhudson |

## Vídeo curto de contingência — a gravar

Com os serviços prontos, gravar uma sequência de 60–90 s: diagrama → portal ativo → Terminal 2 com `make anomalia-id3` → mesmo ID no alerta → PTAX/fallback → DAG em sucesso. Ocultar credenciais e outras janelas pessoais. Salvar o vídeo fora do Git e conferir áudio/legibilidade. O vídeo não foi gravado nesta execução.

## Encerramento e revisão

`make parar-id3` para somente streaming e simulador, preservando dados; os serviços compartilhados permanecem disponíveis. Os ensaios técnicos já registrados não substituem a apresentação. Relatório técnico (9 páginas de conteúdo + apêndice), roteiro PDF e evidências foram revisados e versionados na tag `entrega-3`. Apresentação ao vivo, gravação do vídeo de contingência e envio ao Canvas não foram realizados por este documento.

Fonte editável do PDF: `roteiro-demonstracao.html`. Para recompilar localmente:

```bash
/opt/google/chrome/chrome --headless=new --no-sandbox --disable-dev-shm-usage --no-pdf-header-footer --print-to-pdf="$PWD/docs/entregas/entrega-3/roteiro-demonstracao.pdf" "file://$PWD/docs/entregas/entrega-3/roteiro-demonstracao.html"
```
