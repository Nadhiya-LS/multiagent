import uuid
from django.core.cache import cache
from .water_analysis_processor import WaterAnalysisProcessor
from .biodiversity_analysis_processor import BiodiversityAnalysisProcessor
from .climate_analysis_processor import ClimateAnalysisProcessor
from .envsocial_analysis_processor import EnvSocialAnalysisProcessor



class BaseAnalysisProcessor:
    def get_or_create_session_id(self, user_id):
        cache_key = f"analysis_session_{user_id}"
        session_id = cache.get(cache_key)

        if not session_id:
            session_id = str(uuid.uuid4())
            cache.set(cache_key, session_id, timeout=60 * 60)  # 1 hour

        return session_id

class RouterAgent:

    def __init__(self):
        self.base_processor = BaseAnalysisProcessor()

    def process_agent_txt(self, user_id, agent_type):
        session_id = self.base_processor.get_or_create_session_id(user_id)

        if agent_type == "water":
            WaterAnalysisProcessor().process_multi_heading_txt(
                session_id, user_id,
                "geo_app/data/water.txt",
                "water"
            )

        elif agent_type == "biodiversity":
            BiodiversityAnalysisProcessor().process_multi_heading_txt(
                session_id, user_id,
                "geo_app/data/biodiversity.txt",
                "biodiversity"
            )

        elif agent_type == "climate":
            ClimateAnalysisProcessor().process_multi_heading_txt(
                session_id, user_id,
                "geo_app/data/climate.txt",
                "climate"
            )

        elif agent_type == "esa":
            EnvSocialAnalysisProcessor().process_multi_heading_txt(
                session_id, user_id,
                "geo_app/data/esa.txt",
                "esa"
            )

        else:
            raise ValueError("Invalid agent type")

        return session_id
