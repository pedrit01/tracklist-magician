# Spec Delta

## ADDED Requirements

### Requirement: Tiempo restante realista
Durante el análisis, el tiempo que falta SHALL calcularse con las peticiones que está necesitando de media cada fragmento, no con una por fragmento.

#### Scenario: Sesión acelerada
- **WHEN** los fragmentos ya analizados han necesitado dos peticiones de media
- **THEN** el tiempo restante es el doble que si hubiera bastado con una
