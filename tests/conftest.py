# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from unittest.mock import MagicMock
import google.cloud.logging
import google.auth
import vertexai

# Mock Vertex AI init to prevent it from trying to initialize Vertex AI client on GCP
vertexai.init = MagicMock()

# Mock Google Cloud Logging Client to prevent it from establishing a gRPC connection to GCP Logging API
mock_client = MagicMock()
mock_logger = MagicMock()
mock_client.logger.return_value = mock_logger
google.cloud.logging.Client = MagicMock(return_value=mock_client)

# Mock google.auth.default to return (None, "dummy-project")
# This allows project initialization to succeed without credentials,
# forcing the Gemini client to use the API key.
def mock_default(*args, **kwargs):
    return None, "dummy-project"

google.auth.default = mock_default

# Import AgentEngineApp and override project_id to avoid calling GCP Resource Manager get_project API during set_up()
from app.agent_runtime_app import AgentEngineApp
AgentEngineApp.project_id = lambda self, *args, **kwargs: "dummy-project"
