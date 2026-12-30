# Spec Delta

## ADDED Requirements

### Requirement: Relación con la lista del autor
La pantalla de sesión SHALL indicar si la descripción trae un tracklist y cuántas canciones tiene. Cada canción propuesta o que no esté en la lista SHALL llevar un texto que lo diga, y SHALL avisar cuando el minuto sea aproximado.

#### Scenario: Canción propuesta sin minuto
- **WHEN** una canción se propone sin que el autor diera su minuto
- **THEN** la fila indica que viene de la lista del autor y que el minuto es aproximado

#### Scenario: Sesión sin tracklist publicado
- **WHEN** la descripción no trae ninguno
- **THEN** no aparece ningún texto sobre la lista
