import json
from faker import Faker

fake = Faker()
Faker.seed(42)  # same data every run

records = []
for i in range(100):
    records.append({
        "id": i + 1,
        "name": fake.name(),
        "email": fake.email(),
        "phone": fake.phone_number(),
        "account_number": fake.bothify("####-####-####"),
        "address": fake.address().replace("\n", ", "),
        "order_id": fake.bothify("ORD-######"),
        "refund_status": fake.random_element(["pending", "approved", "denied"]),
    })

with open("data/records.json", "w") as f:
    json.dump(records, f, indent=2)

print(f"Wrote {len(records)} records")