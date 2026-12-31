# Spec Delta

## MODIFIED Requirements

### Requirement: Listado de sesiones
El sistema SHALL listar todas las sesiones, de la más reciente a la más antigua, con título, canal, plataforma, duración, estado, fecha, número de canciones y porcentaje identificado. De las que tienen un tracklist incompleto SHALL indicar qué parte se ha analizado, y de las que han fallado, el motivo. El listado SHALL estar paginado.

#### Scenario: Más de una página
- **WHEN** hay 60 sesiones y la página es de 25
- **THEN** se muestran las 25 primeras, el total y la forma de ver las demás

#### Scenario: Sesiones sin terminar
- **WHEN** hay sesiones en cola, en curso o fallidas
- **THEN** aparecen en el listado con su estado

#### Scenario: Análisis parado con canciones
- **WHEN** un análisis ha fallado con 6 canciones al 58 %
- **THEN** la sesión aparece como fallida, con el motivo, sus 6 canciones y el 58 % analizado

#### Scenario: Buscar una canción de un análisis parado
- **WHEN** el usuario busca una de esas 6 canciones
- **THEN** la búsqueda encuentra la sesión
