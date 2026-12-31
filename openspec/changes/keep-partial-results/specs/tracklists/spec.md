# Spec Delta

## ADDED Requirements

### Requirement: Tramos sin analizar
El tracklist SHALL distinguir los tramos por los que no se ha llegado a preguntar de los que se analizaron sin reconocer nada. Se aplica el mismo mínimo que a los tramos sin identificar: 90 segundos.

#### Scenario: Análisis parado
- **WHEN** un análisis de 62 minutos se para en 36:00 y desde 33:00 no reconocía nada
- **THEN** hay un tramo sin identificar de 33:00 a 36:00 y otro sin analizar de 36:00 al final

#### Scenario: La biblioteca reconoce canciones más adelante
- **WHEN** el motor se para en 36:00 y la biblioteca ha reconocido una canción de 45:00 a 48:00
- **THEN** la canción aparece, con un tramo sin analizar antes y otro después

#### Scenario: Fragmento suelto sin respuesta
- **WHEN** falta la respuesta de un solo fragmento en mitad de un tramo sin identificar
- **THEN** el tramo no se divide

#### Scenario: Lista del autor
- **WHEN** la descripción publica con su minuto una canción que cae en un tramo sin analizar
- **THEN** aparece como propuesta, igual que en un tramo sin identificar
