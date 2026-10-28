```mermaid
erDiagram
    DRIVER ||..o{ ENROLLMENT : has
    DRIVER {
        string id PK
        string name
        string email
        int carBoxCapacity
        int carBoxCapacityOverride
    }
    EVENT ||..o{ ENROLLMENT: has
    EVENT {
        string id PK
        int year
        int giftPriceLimitInCents
        int familyAcceptanceCap
    }
    ENROLLMENT {
        string id PK
        string driverId FK "unique with eventId"
        string eventId FK "unique with driverId"
        EnrollmentStatus status "pending_route,
        assigned_route,
        acknowledged_route,
        confirmed_loadout,
        delivering,
        finished,
        withdrew"
    }

    ENROLLMENT ||--O{ ROUTE : is_assigned
    ROUTE O|--|{ STOP: has
```