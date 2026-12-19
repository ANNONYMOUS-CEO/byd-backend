from app.config import settings

if settings.USE_MOCK_DB:
    from mongomock_motor import AsyncMongoMockClient as _Client
else:
    from motor.motor_asyncio import AsyncIOMotorClient as _Client

client = _Client(settings.MONGO_URI) if not settings.USE_MOCK_DB else _Client()
db = client[settings.DB_NAME]


async def create_indexes() -> None:
    await db.users.create_index("email", unique=True)
    await db.customers.create_index("ownerId", unique=True)
    await db.customers.create_index("ownerIdHistory")
    await db.customers.create_index("staffId")
    await db.bookings.create_index([("status", 1), ("createdAt", -1)])
    await db.bookings.create_index("customerId")
    await db.leads.create_index([("stage", 1), ("createdAt", -1)])
    await db.notifications.create_index([("to", 1), ("createdAt", -1)])
