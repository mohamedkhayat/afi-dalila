"""The guards trust tool results, so a tool must never hand back what the model passed in: an invented id or figure
echoed by a tool would pass the tag and figure guards."""
import json

import pytest

from dalila import tools

SENTINELS = ("424242", "ZZ-INVENTED")


@pytest.mark.parametrize("name,args", [
    ("get_zone", {"zone_id": "424242"}),
    ("zone_rules", {"zone_id": "424242", "activite": "ZZ-INVENTED 424242"}),
    ("zone_rules", {"zone_id": "990001", "activite": "ZZ-INVENTED 424242"}),
    ("voisinage", {"lot_id": "424242"}),
    ("guide_service", {"faits": {"objet": "ZZ-INVENTED", "zone_id": "424242", "lot_id": "424242"}}),
    ("fiche_service", {"service": "ZZ-INVENTED", "faits": {"zone_id": "424242"}}),
    ("search_lots", {"zone": "424242", "sort": "ZZ-INVENTED", "surface_min": 424242}),
    ("search_sources", {"query": "ZZ-INVENTED 424242"}),
    ("contact_afi", {"besoin": "ZZ-INVENTED 424242"}),
])
def test_no_tool_echoes_its_arguments(conn, name, args):
    out = json.dumps(tools.REGISTRY[name](**args), ensure_ascii=False)
    assert not any(s in out for s in SENTINELS), out[:300]
