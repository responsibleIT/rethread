"""Print the OpenAPI schema, for generating the frontend types: `python -m app.export_openapi`."""

import json

from app.config import Settings
from app.main import create_app

if __name__ == "__main__":
    print(json.dumps(create_app(Settings()).openapi(), indent=2))
