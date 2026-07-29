# Viagens, rotas e documentos fiscais

Esta etapa cria uma camada logistica propria para viagens, separada da base operacional de transportes do terminal.

## Conceito

Uma viagem pode nascer de diferentes origens operacionais:

- carregamento no terminal;
- carregamento na usina;
- carregamento em cliente;
- terceiro/agregado;
- outras origens.

A viagem passa a ser a entidade que conecta:

- CT-e;
- MDF-e;
- CIOT;
- contrato com terceiro;
- cavalo/veiculo;
- motorista;
- origem, destino e rota;
- peso, volumes, valor da carga e frete.

## Tabelas

- `erp_routes`: cadastro de rotas por origem/destino.
- `erp_trips`: controle de viagens.
- `erp_trip_cte_links`: vinculo entre viagens e CT-e.

## Rotas

O cadastro de rotas aceita origem e destino por:

- CEP;
- endereco;
- cidade/UF;
- coordenadas latitude/longitude.

O calculo de distancia funciona assim:

1. Se houver provedor OSRM configurado em `trip_management.osrm_url`, usa rota rodoviaria.
2. Se houver coordenadas e nao houver provedor, calcula distancia geodesica por Haversine.
3. Se nao houver coordenadas, permite distancia manual informada pelo usuario.

Campos principais:

- codigo e nome da rota;
- origem e destino;
- distancia em km;
- fonte da distancia;
- duracao estimada;
- pedagio estimado.

## Criacao de viagem a partir de CT-e

A tela `Criar viagem por CT-e` recebe o ID do CT-e e carrega os dados disponiveis no payload/documento:

- numero do transporte;
- placa do cavalo;
- origem/destino;
- valor do frete;
- valor da carga;
- peso;
- volumes;
- observacoes.

O usuario completa apenas o que estiver faltando, como:

- origem operacional;
- motorista;
- CPF do motorista;
- carretas;
- previsao de saida/chegada;
- distancia, quando ainda nao calculada.

Ao criar, o Expedire grava a viagem em `erp_trips` e o vinculo em `erp_trip_cte_links`.

## Uso posterior

A viagem e a base recomendada para gerar MDF-e, CIOT e contratos com terceiros. Esses documentos devem consumir os dados da viagem e dos CT-e vinculados, evitando preenchimento duplicado.
