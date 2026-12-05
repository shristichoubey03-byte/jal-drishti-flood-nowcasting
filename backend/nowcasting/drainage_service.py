from typing import Dict, List, Any
from .models import DrainageSegment

class DrainageService:
    """
    Drainage Network Service.
    Handles drainage layer statistics, discharge aggregation, and blockage analysis.
    """

    @classmethod
    def get_network_summary(cls, pilot_area_id: int = None) -> Dict[str, Any]:
        """Calculates drainage capacity summary for pilot area or full network."""
        qs = DrainageSegment.objects.all()
        if pilot_area_id:
            qs = qs.filter(pilot_area_id=pilot_area_id)

        count = qs.count()
        if count == 0:
            return {
                'total_drains_count': 0,
                'total_capacity_cusec': 0.0,
                'average_blockage_pct': 0.0,
                'total_pump_capacity_lps': 0.0,
                'data_status': 'REAL_PARTIAL'
            }

        total_cap = sum(d.capacity_cusec for d in qs)
        avg_blockage = sum(d.blockage_percentage for d in qs) / float(count)
        total_pumps = sum(d.pump_capacity_lps for d in qs)

        return {
            'total_drains_count': count,
            'total_capacity_cusec': round(total_cap, 2),
            'average_blockage_pct': round(avg_blockage, 1),
            'total_pump_capacity_lps': round(total_pumps, 1),
            'source': 'Delhi Drainage Master Plan / PWD Dataset',
            'data_status': 'REAL'
        }
