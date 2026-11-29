import os

# Must be set before litellm is first imported: avoids a network fetch of the model-cost map.
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
