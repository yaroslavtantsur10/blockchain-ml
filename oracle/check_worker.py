import json
import logging

from worker import create_sepolia_worker

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

worker = create_sepolia_worker()

print("NETWORK:", worker.chain_id)
print("REGISTRY:", worker.registry.address)
print("ORACLE:", worker.account.address)
print("MODEL ID:", worker.model_id)
print("MODEL VERSION:", worker.engine.version)
print("MODEL HASH:", worker.engine.model_hash)
print("DEVICE:", worker.engine.device)

result = worker.process_request(
    request_id=1,
    dry_run=True
)

assert result["status"] == "already_processed"

print(json.dumps(result, indent=2))

print("IDEMPOTENCY CHECK PASSED")
print("ORACLE PREFLIGHT PASSED")
print("NO TRANSACTIONS SENT")
