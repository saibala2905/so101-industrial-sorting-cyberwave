import os
from dotenv import load_dotenv
from cyberwave import Cyberwave

load_dotenv()  # loads CYBERWAVE_API_KEY from .env
cw = Cyberwave(api_key=os.environ["CYBERWAVE_API_KEY"])

print("=== ENVIRONMENTS ===")
envs = cw.environments.list()
for e in envs:
    print(f"Name: {e.name}")
    print(f"UUID: {e.uuid}")
    print(f"Slug: {getattr(e, 'slug', 'N/A')}\n")

# If you want to grab the SO-101 twin UUID inside your environment:
if envs:
    target_env = envs[0]  # change index if you have multiple environments
    print(f"=== TWINS IN: {target_env.name} ===")
    for t in cw.twins.list(environment_id=target_env.uuid):
        print(f"Name: {t.name} | UUID: {t.uuid}")