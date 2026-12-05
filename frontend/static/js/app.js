const { useState, useEffect, useRef, useCallback, useMemo } = React;

const API_BASE = '/api';

const RISK_COLORS = {
  SAFE:     '#10b981',
  LOW:      '#f59e0b',
  MODERATE: '#f97316',
  HIGH:     '#ef4444',
};

const POPULAR_LOCATIONS = [
  { id: 'cp', name: 'Connaught Place (Central)', short: 'Connaught', lat: 28.6315, lng: 77.2167 },
  { id: 'kashmere_gate', name: 'Kashmere Gate ISBT', short: 'Kashmere', lat: 28.6675, lng: 77.2330 },
  { id: 'aiims', name: 'AIIMS New Delhi', short: 'AIIMS', lat: 28.5672, lng: 77.2100 },
  { id: 'ito', name: 'ITO Junction / Vikas Minar', short: 'ITO', lat: 28.6310, lng: 77.2450 },
  { id: 'dhaula_kuan', name: 'Dhaula Kuan Metro', short: 'Dhaula Kuan', lat: 28.5925, lng: 77.1600 },
  { id: 'airport_t3', name: 'IGI Airport Terminal 3', short: 'Airport T3', lat: 28.5562, lng: 77.0850 },
  { id: 'lajpat_nagar', name: 'Lajpat Nagar Central', short: 'Lajpat Ngr', lat: 28.5700, lng: 77.2400 },
  { id: 'pul_prahladpur', name: 'Pul Prahladpur / MB Road', short: 'MB Road', lat: 28.5110, lng: 77.2960 },
  { id: 'badli', name: 'Badli-Bawana Road (North Delhi)', short: 'Badli', lat: 28.7425, lng: 77.1320 },
  { id: 'bhalswa', name: 'Bhalswa / Jahangirpuri Outfall', short: 'Bhalswa', lat: 28.7416, lng: 77.1719 },
  { id: 'gk1', name: 'Greater Kailash-1 (N-Block)', short: 'GK-1', lat: 28.5519, lng: 77.2358 },
];

const QUICK_SCENARIOS = [
  { id: 'sc-cp-kg', label: 'CP → Kashmere Gate (Minto Underpass Submerged)', from: 'cp', to: 'kashmere_gate' },
  { id: 'sc-aiims-ito', label: 'AIIMS → ITO (Ashram Sump vs Central Vista)', from: 'aiims', to: 'ito' },
  { id: 'sc-dk-t3', label: 'Dhaula Kuan → Airport T3 (Mahipalpur vs Cantt)', from: 'dhaula_kuan', to: 'airport_t3' },
  { id: 'sc-ln-mb', label: 'Lajpat Nagar → MB Road (Flooded Sump vs Surajkund)', from: 'lajpat_nagar', to: 'pul_prahladpur' },
];

const TIME_STEPS = [
  { id: 'now', label: 'LIVE NOW', sub: 'Real-Time Sensor' },
  { id: '30m', label: '+30 MIN',  sub: 'Short Nowcast' },
  { id: '1h',  label: '+1 HOUR',  sub: 'Hydraulic Peak' },
  { id: '2h',  label: '+2 HOURS', sub: 'Receding Curve' },
  { id: '3h',  label: '+3 HOURS', sub: 'Runoff Clearance' },
];

const DEM_ZONES = [
  { name: 'Delhi Ridge High Ground (Northern & Central Ridge)', range: '230m – 255m AMSL', vuln: 'Very Low (0% Risk)', soil: 'Rocky Quartzite Terrain' },
  { name: 'South Delhi Uplands (GK-1, Saket, Vasant Kunj)', range: '218m – 238m AMSL', vuln: 'Low (5% Depression Risk)', soil: 'Moderate Infiltration' },
  { name: 'Central Plains (Connaught Place, Karol Bagh, ITO)', range: '208m – 216m AMSL', vuln: 'Moderate (25% Runoff)', soil: 'Paved Urban Catchment' },
  { name: 'Yamuna Floodplain & North Delhi Basin (Bhalswa / Burari)', range: '198m – 206m AMSL', vuln: 'High (75% Risk)', soil: 'Alluvial Saturated Soil' },
  { name: 'Engineered Underpass Sump Basins (Minto / Savitri)', range: '194m – 198m AMSL', vuln: 'Critical (95% Flash Risk)', soil: 'Impermeable Concrete Sump' },
];

function StatusBadge({ status }) {
  const cls = {
    REAL: 'badge badge-real',
    DERIVED: 'badge badge-derived',
    SYNTHETIC: 'badge badge-synthetic',
  }[status?.toUpperCase?.()] || 'badge badge-derived';
  return <span className={cls}>{status}</span>;
}

function RiskBadge({ level }) {
  const cls = {
    SAFE: 'badge badge-safe',
    LOW: 'badge badge-low',
    MODERATE: 'badge badge-moderate',
    HIGH: 'badge badge-high',
    HAZARDOUS: 'badge badge-high',
    CAUTION: 'badge badge-low',
  }[level] || 'badge badge-safe';
  return <span className={cls}>{level || 'SAFE'}</span>;
}

function App() {
  // Core Backend State
  const [pilotAreas, setPilotAreas] = useState([]);
  const [activePilot, setActivePilot] = useState(null);
  const [roads, setRoads] = useState([]);
  const [drains, setDrains] = useState([]);
  const [hotspots, setHotspots] = useState([]);
  const [reports, setReports] = useState([]);
  const [weather, setWeather] = useState(null);
  const [forecastWeather, setForecastWeather] = useState(null);

  // Navigation & Route State
  const [fromId, setFromId] = useState('cp');
  const [toId, setToId] = useState('kashmere_gate');
  const [activeScenarioId, setActiveScenarioId] = useState('sc-cp-kg');
  const [routeMode, setRouteMode] = useState('both'); // 'both' | 'safe' | 'danger'
  const [routeData, setRouteData] = useState(null);
  const [calculatingRoute, setCalculatingRoute] = useState(false);

  // Nowcast Timeline State
  const [timeHorizon, setTimeHorizon] = useState('now');
  const [isPlaying, setIsPlaying] = useState(false);

  // Panels & Map Layer Toggles
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);
  const [sidebarTab, setSidebarTab] = useState('intelligence'); // 'intelligence' | 'alerts' | 'hydraulics'
  const [showTurnByTurn, setShowTurnByTurn] = useState(false);
  const [isLegendOpen, setIsLegendOpen] = useState(false);
  const [isPinsOpen, setIsPinsOpen] = useState(true);
  const [showIncidentPins, setShowIncidentPins] = useState(true);
  const [showMonitoredRoads, setShowMonitoredRoads] = useState(true);
  const [showDrainsLayer, setShowDrainsLayer] = useState(false);
  const [selectedRoad, setSelectedRoad] = useState(null);
  const [roadExplanation, setRoadExplanation] = useState(null);

  // Modals
  const [showWeatherModal, setShowWeatherModal] = useState(false);
  const [showDemModal, setShowDemModal] = useState(false);
  const [showReportModal, setShowReportModal] = useState(false);
  const [showSourceModal, setShowSourceModal] = useState(false);

  // Map Refs
  const mapRef = useRef(null);
  const mapInstance = useRef(null);
  const layersRef = useRef({ boundary: null, drains: null, roads: null, incidents: null, routes: null });
  const chartRef = useRef(null);
  const chartInstance = useRef(null);

  // Combined selectable locations (Popular Delhi hubs + Pilot roads)
  const allLocationOptions = useMemo(() => {
    const list = [...POPULAR_LOCATIONS];
    roads.forEach(r => {
      const coords = r.coordinates_geojson?.coordinates;
      if (!coords?.length) return;
      const mid = coords[Math.floor(coords.length / 2)];
      list.push({
        id: `road-${r.id}`,
        name: `${r.name} (${r.road_id})`,
        short: r.name.split('(')[0].trim().slice(0, 14),
        lat: mid[1],
        lng: mid[0],
      });
    });
    return list;
  }, [roads]);

  const fromLoc = allLocationOptions.find(l => l.id === fromId) || POPULAR_LOCATIONS[0];
  const toLoc = allLocationOptions.find(l => l.id === toId) || POPULAR_LOCATIONS[1];

  /* ── Initialize Map (Dark Hybrid Satellite + Roads + Labels) ── */
  useEffect(() => {
    if (!mapRef.current || mapInstance.current) return;
    const map = L.map(mapRef.current, {
      zoomControl: false,
      attributionControl: false,
      fadeAnimation: false,
    }).setView([28.645, 77.222], 13);

    const satLayer = L.tileLayer(
      'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
      { maxZoom: 19, className: 'sat-imagery-layer' }
    );
    const transLayer = L.tileLayer(
      'https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Transportation/MapServer/tile/{z}/{y}/{x}',
      { maxZoom: 19 }
    );
    const placesLayer = L.tileLayer(
      'https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}',
      { maxZoom: 19 }
    );

    satLayer.addTo(map);
    transLayer.addTo(map);
    placesLayer.addTo(map);

    L.control.attribution({ prefix: false })
      .addAttribution('© Esri World Imagery & Transportation | Open-Meteo | Jal Drishti')
      .addTo(map);
    L.control.zoom({ position: 'bottomright' }).addTo(map);

    mapInstance.current = map;

    const invalidate = () => map.invalidateSize(false);
    const t1 = setTimeout(invalidate, 120);
    const t2 = setTimeout(invalidate, 450);
    let ro = null;
    if (typeof ResizeObserver !== 'undefined') {
      ro = new ResizeObserver(() => map.invalidateSize(false));
      ro.observe(mapRef.current);
    }
    window.addEventListener('resize', invalidate);

    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
      if (ro) ro.disconnect();
      window.removeEventListener('resize', invalidate);
    };
  }, []);

  /* ── Initial Data Fetch ── */
  useEffect(() => {
    loadInitialData();
    const timer = setInterval(loadWeatherOnly, 600000);
    return () => clearInterval(timer);
  }, []);

  /* ── Nowcast Auto-Play Loop ── */
  useEffect(() => {
    if (!isPlaying) return;
    const ids = TIME_STEPS.map(t => t.id);
    const iv = setInterval(() => {
      setTimeHorizon(prev => ids[(ids.indexOf(prev) + 1) % ids.length]);
    }, 2200);
    return () => clearInterval(iv);
  }, [isPlaying]);

  /* ── Auto-Compute Both Routes when endpoints or horizon change ── */
  useEffect(() => {
    computeBothRoutes(fromLoc, toLoc, timeHorizon, activePilot?.id, true);
  }, [fromId, toId, timeHorizon, activePilot?.id]);

  /* ── Re-render Map Layers ── */
  useEffect(() => {
    if (!mapInstance.current) return;
    renderMapLayers();
  }, [activePilot, roads, drains, hotspots, reports, timeHorizon, routeData, routeMode, showIncidentPins, showMonitoredRoads, showDrainsLayer, selectedRoad]);

  useEffect(() => {
    if (selectedRoad && sidebarTab === 'hydraulics' && chartRef.current) {
      renderRoadMiniChart();
    }
  }, [selectedRoad, sidebarTab]);

  const loadInitialData = async () => {
    try {
      const [pilotsRes, weatherRes, forecastRes] = await Promise.all([
        fetch(`${API_BASE}/pilot-areas/`).then(r => r.json()),
        fetch(`${API_BASE}/weather/current/`).then(r => r.json()),
        fetch(`${API_BASE}/weather/forecast/`).then(r => r.json()),
      ]);
      setPilotAreas(pilotsRes);
      const active = pilotsRes.find(p => p.is_active) || pilotsRes[0];
      setActivePilot(active);
      setWeather(weatherRes);
      setForecastWeather(forecastRes);
      if (active) await loadPilotLayers(active.id);
    } catch (e) { console.error(e); }
  };

  const loadPilotLayers = async (pilotId) => {
    try {
      const [roadsRes, drainsRes, spotsRes, repsRes] = await Promise.all([
        fetch(`${API_BASE}/roads/?pilot_area=${pilotId}`).then(r => r.json()),
        fetch(`${API_BASE}/drainage/?pilot_area=${pilotId}`).then(r => r.json()),
        fetch(`${API_BASE}/historical-events/?pilot_area=${pilotId}`).then(r => r.json()),
        fetch(`${API_BASE}/citizen-reports/`).then(r => r.json()),
      ]);
      setRoads(roadsRes);
      setDrains(drainsRes);
      setHotspots(spotsRes);
      setReports(repsRes);
    } catch (e) { console.error(e); }
  };

  const loadWeatherOnly = async () => {
    try {
      const [weatherRes, forecastRes] = await Promise.all([
        fetch(`${API_BASE}/weather/current/`).then(r => r.json()),
        fetch(`${API_BASE}/weather/forecast/`).then(r => r.json()),
      ]);
      setWeather(weatherRes);
      setForecastWeather(forecastRes);
    } catch (e) {}
  };

  const computeBothRoutes = async (orig, dest, horizon, pilotId, fitMap = false) => {
    if (!orig || !dest) return;
    setCalculatingRoute(true);
    try {
      const res = await fetch(`${API_BASE}/routes/calculate/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pilot_area_id: pilotId,
          origin_lat: orig.lat,
          origin_lon: orig.lng,
          dest_lat: dest.lat,
          dest_lon: dest.lng,
          time_horizon: horizon,
        }),
      }).then(r => r.json());
      setRouteData(res);
      if (fitMap && mapInstance.current) {
        const bounds = L.latLngBounds([[orig.lat, orig.lng], [dest.lat, dest.lng]]);
        (res?.safe_alternative_route?.path_geojson?.coordinates || []).forEach(c => bounds.extend([c[1], c[0]]));
        (res?.direct_route?.path_geojson?.coordinates || []).forEach(c => bounds.extend([c[1], c[0]]));
        mapInstance.current.fitBounds(bounds, {
          paddingTopLeft: [110, 175],
          paddingBottomRight: [isSidebarOpen ? 430 : 40, 120],
          maxZoom: 14,
          animate: true,
        });
      }
    } catch (e) { console.error(e); }
    setCalculatingRoute(false);
  };

  const handlePilotChange = async (pilotId) => {
    const sel = pilotAreas.find(p => p.id === parseInt(pilotId, 10));
    if (!sel) return;
    setActivePilot(sel);
    setSelectedRoad(null);
    try {
      await fetch(`${API_BASE}/pilot-areas/${pilotId}/activate/`, { method: 'POST' });
      await loadPilotLayers(pilotId);
      await loadWeatherOnly();
      if (mapInstance.current && sel.center_lat && sel.center_lon) {
        mapInstance.current.flyTo([sel.center_lat, sel.center_lon], sel.zoom || 13, { duration: 1.0 });
      }
    } catch (e) {}
  };

  const handleScenarioClick = (sc) => {
    setActiveScenarioId(sc.id);
    setFromId(sc.from);
    setToId(sc.to);
    setIsSidebarOpen(true);
    setSidebarTab('intelligence');
  };

  const handleSwapPoints = () => {
    setActiveScenarioId('');
    setFromId(toId);
    setToId(fromId);
  };

  const handleClearRoute = () => {
    setRouteData(null);
    setActiveScenarioId('');
  };

  const handleRoadSelect = async (road) => {
    setSelectedRoad(road);
    setIsSidebarOpen(true);
    setSidebarTab('hydraulics');
    try {
      const exp = await fetch(`${API_BASE}/roads/${road.id}/explanation/`).then(r => r.json());
      setRoadExplanation(exp);
    } catch (e) {}
  };

  /* ── Render Leaflet Map Layers ── */
  const renderMapLayers = () => {
    const map = mapInstance.current;
    if (!map) return;
    map.invalidateSize(false);
    Object.values(layersRef.current).forEach(l => l && map.removeLayer(l));

    // Pilot Boundary
    if (activePilot?.boundary_geojson) {
      layersRef.current.boundary = L.geoJSON(activePilot.boundary_geojson, {
        style: { color: '#38bdf8', weight: 2, dashArray: '6 5', fillOpacity: 0.04, fillColor: '#38bdf8' }
      }).addTo(map);
    }

    // PWD Drains
    if (showDrainsLayer) {
      const drainGroup = L.layerGroup().addTo(map);
      drains.forEach(d => {
        if (!d.coordinates_geojson) return;
        const layer = L.geoJSON(d.coordinates_geojson, {
          style: { color: '#22d3ee', weight: 3, opacity: 0.85, dashArray: '5 4' }
        });
        layer.bindTooltip(`<b>${d.name}</b><br/>Blockage: ${d.blockage_percentage}% | ${d.capacity_cusec} cusec`);
        drainGroup.addLayer(layer);
      });
      layersRef.current.drains = drainGroup;
    }

    // Monitored Pilot Roads
    if (showMonitoredRoads) {
      const roadGroup = L.layerGroup().addTo(map);
      roads.forEach(r => {
        if (!r.coordinates_geojson) return;
        const step = r.forecast_series?.[timeHorizon];
        const riskLevel = step?.risk_level || r.current_risk_level || 'SAFE';
        const depthCm = step?.predicted_depth_cm ?? r.current_predicted_depth_cm ?? 0;
        const color = RISK_COLORS[riskLevel] || '#10b981';
        const isSel = selectedRoad?.id === r.id;
        const line = L.geoJSON(r.coordinates_geojson, {
          style: { color, weight: isSel ? 7 : 4, opacity: isSel ? 1 : 0.85 }
        });
        line.on('click', () => handleRoadSelect(r));
        line.bindTooltip(`<div style="padding:4px 8px;font-size:11.5px;">
          <b>${r.name}</b><br/>Depth (${timeHorizon.toUpperCase()}): <b style="color:${color}">${depthCm} cm</b> (${riskLevel})
        </div>`);
        roadGroup.addLayer(line);
      });
      layersRef.current.roads = roadGroup;
    }

    // Incident Pins (Hotspots + Citizen Reports + Delhi Key Alerts)
    if (showIncidentPins) {
      const incGroup = L.layerGroup().addTo(map);

      hotspots.forEach(h => {
        const icon = L.divIcon({
          className: '',
          iconSize: [28, 28],
          iconAnchor: [14, 14],
          html: `<div class="incident-circle-pin" style="background:linear-gradient(135deg,#f59e0b,#d97706);">⚠</div>`,
        });
        const m = L.marker([h.latitude, h.longitude], { icon });
        m.bindPopup(`<div style="padding:10px 12px;max-width:240px;">
          <div style="color:#fbbf24;font-weight:800;font-size:11px;margin-bottom:3px;">HISTORICAL HOTSPOT</div>
          <div style="font-weight:700;font-size:12.5px;color:#fff;margin-bottom:4px;">${h.location}</div>
          <div style="font-size:11px;color:#cbd5e1;">${h.description || ''}</div>
        </div>`);
        incGroup.addLayer(m);
      });

      reports.forEach(rp => {
        const bg = rp.severity === 'HIGH' || rp.severity === 'CRITICAL'
          ? 'linear-gradient(135deg,#ef4444,#b91c1c)'
          : 'linear-gradient(135deg,#f97316,#ea580c)';
        const icon = L.divIcon({
          className: '',
          iconSize: [28, 28],
          iconAnchor: [14, 14],
          html: `<div class="incident-circle-pin" style="background:${bg};">🚨</div>`,
        });
        const m = L.marker([rp.latitude, rp.longitude], { icon });
        m.bindPopup(`<div style="padding:10px 12px;max-width:240px;">
          <div style="color:#f87171;font-weight:800;font-size:10.5px;margin-bottom:4px;">${rp.category} · ${rp.severity}</div>
          <div style="font-size:11.5px;color:#f8fafc;">${rp.description}</div>
        </div>`);
        incGroup.addLayer(m);
      });

      // Key Central Delhi bottleneck pins matching visual map context
      [
        { lat: 28.6345, lng: 77.2245, title: 'Minto Bridge Underpass', desc: 'Severe waterlogging sump bottleneck during heavy rain.', bg: 'linear-gradient(135deg,#f59e0b,#d97706)', icon: '⚠' },
        { lat: 28.6510, lng: 77.1570, title: 'Zakhira Underpass Alert', desc: 'Traffic Police alert: 2ft stagnation under railway bridge.', bg: 'linear-gradient(135deg,#ef4444,#b91c1c)', icon: '🚗' },
        { lat: 28.6280, lng: 77.1100, title: 'Tilak Nagar / Najafgarh Drain', desc: 'Slow moving traffic due to drain overflow.', bg: 'linear-gradient(135deg,#f97316,#ea580c)', icon: '🌊' },
      ].forEach(p => {
        const icon = L.divIcon({
          className: '',
          iconSize: [28, 28],
          iconAnchor: [14, 14],
          html: `<div class="incident-circle-pin" style="background:${p.bg};">${p.icon}</div>`,
        });
        const m = L.marker([p.lat, p.lng], { icon }).bindPopup(
          `<div style="padding:10px 12px;max-width:220px;"><b style="color:#fff">${p.title}</b><div style="font-size:11px;color:#cbd5e1;margin-top:4px;">${p.desc}</div></div>`
        );
        incGroup.addLayer(m);
      });

      layersRef.current.incidents = incGroup;
    }

    // Safe & Danger Route Polylines + Pill Markers
    if (routeData) {
      const routeGroup = L.layerGroup().addTo(map);
      const danger = routeData.direct_route;
      const safe = routeData.safe_alternative_route;

      if ((routeMode === 'both' || routeMode === 'danger') && danger?.path_geojson) {
        const glow = L.geoJSON(danger.path_geojson, {
          style: { color: '#ef4444', weight: 13, opacity: 0.25 }
        });
        const line = L.geoJSON(danger.path_geojson, {
          style: { color: '#ef4444', weight: 5, opacity: 0.96, dashArray: '10 8' }
        });
        line.bindTooltip(`<div style="padding:6px 10px;font-size:11.5px;">
          <b style="color:#f87171;">ROUTE 2 (DANGER)</b><br/>
          ${danger.distance_km} km · ${danger.estimated_duration_mins} min · Max Depth: ${danger.max_water_depth_cm} cm
        </div>`, { sticky: true });
        routeGroup.addLayer(glow);
        routeGroup.addLayer(line);
      }

      if ((routeMode === 'both' || routeMode === 'safe') && safe?.path_geojson) {
        const glow = L.geoJSON(safe.path_geojson, {
          style: { color: '#10b981', weight: 14, opacity: 0.30 }
        });
        const line = L.geoJSON(safe.path_geojson, {
          style: { color: '#10b981', weight: 6, opacity: 0.98 }
        });
        line.bindTooltip(`<div style="padding:6px 10px;font-size:11.5px;">
          <b style="color:#34d399;">ROUTE 1 (SAFE DETOUR)</b><br/>
          ${safe.distance_km} km · ${safe.estimated_duration_mins} min · Max Depth: ${safe.max_water_depth_cm} cm
        </div>`, { sticky: true });
        routeGroup.addLayer(glow);
        routeGroup.addLayer(line);
      }

      // START & DEST Pill Markers matching uploaded screenshot
      const startIcon = L.divIcon({
        className: 'route-pin-marker',
        iconSize: [160, 32],
        iconAnchor: [80, 16],
        html: `<div class="pin-badge pin-origin"><span style="width:8px;height:8px;border-radius:50%;background:#a7f3d0;display:inline-block;"></span> START: ${fromLoc.short}</div>`,
      });
      const destIcon = L.divIcon({
        className: 'route-pin-marker',
        iconSize: [160, 32],
        iconAnchor: [80, 16],
        html: `<div class="pin-badge pin-dest">🏁 DEST: ${toLoc.short}</div>`,
      });

      routeGroup.addLayer(L.marker([fromLoc.lat, fromLoc.lng], { icon: startIcon, zIndexOffset: 500 }));
      routeGroup.addLayer(L.marker([toLoc.lat, toLoc.lng], { icon: destIcon, zIndexOffset: 500 }));

      layersRef.current.routes = routeGroup;
    }
  };

  const renderRoadMiniChart = () => {
    if (!chartRef.current || !selectedRoad) return;
    chartInstance.current?.destroy();
    const keys = ['now', '30m', '1h', '2h', '3h'];
    const series = selectedRoad.forecast_series || {};
    chartInstance.current = new Chart(chartRef.current.getContext('2d'), {
      data: {
        labels: ['Now', '+30m', '+1h', '+2h', '+3h'],
        datasets: [
          {
            type: 'line',
            label: 'Depth (cm)',
            data: keys.map(k => series[k]?.predicted_depth_cm || 0),
            borderColor: '#38bdf8',
            backgroundColor: 'rgba(56,189,248,0.16)',
            fill: true,
            tension: 0.35,
          },
          {
            type: 'bar',
            label: 'Rain (mm/h)',
            data: keys.map(k => series[k]?.rainfall_mm_hr || 0),
            backgroundColor: 'rgba(16,185,129,0.3)',
            borderColor: '#10b981',
            borderWidth: 1,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: '#cbd5e1', font: { size: 10 } } } },
        scales: {
          x: { ticks: { color: '#94a3b8', font: { size: 9 } }, grid: { color: 'rgba(148,163,184,0.1)' } },
          y: { ticks: { color: '#38bdf8', font: { size: 9 } }, grid: { color: 'rgba(148,163,184,0.1)' } },
        },
      },
    });
  };

  // Derived display values for the differentiation table
  const currentRain = weather?.current?.rain_intensity_mm_hr ?? weather?.current?.precipitation_mm ?? 0;
  const currentTemp = weather?.current?.temperature_c ?? '28.4';
  const totalAlerts = reports.length + hotspots.length;

  const dangerObj = routeData?.direct_route;
  const safeObj = routeData?.safe_alternative_route;
  const safeDepthDisplay = safeObj ? `${safeObj.max_water_depth_cm} cm (Flood-Free)` : '0.0 cm (Flood-Free)';
  const dangerDepthDisplay = dangerObj
    ? (dangerObj.max_water_depth_cm > 0
      ? `${dangerObj.max_water_depth_cm} cm (Submerged)`
      : `Bottleneck Risk (${dangerObj.status})`)
    : 'Bottleneck Risk';

  const rainfallStatusLabel = currentRain >= 30 ? 'HEAVY DOWNPOUR' : currentRain >= 5 ? 'MODERATE RAIN' : 'LIVE MONITORED';

  return (
    <div className={`flood-route-app${!isSidebarOpen ? ' sidebar-closed' : ''}`}>

      {/* ── FULLSCREEN INTERACTIVE MAP ───────────────────────────────── */}
      <main className="main-map-area">
        <div ref={mapRef} className="map-view-canvas satellite-dark-tiles" />
      </main>

      {/* ── TOP FLOATING NAVBAR STACK ────────────────────────────────── */}
      <header className="top-nav-container">
        {/* Row 1: Brand + Live Telemetry Pills */}
        <div className="brand-status-bar">
          <div className="brand-badge-group">
            <div className="brand-logo-glow">➤</div>
            <div>
              <div className="brand-title-row">
                <span className="brand-title">FLOOD ROUTE</span>
                <span className="live-now-pill">LIVE NOWCASTING</span>
                <select
                  className="telemetry-pill"
                  style={{ padding: '3px 8px', fontSize: 10.5 }}
                  value={activePilot?.id || ''}
                  onChange={e => handlePilotChange(e.target.value)}
                  title="Switch Pilot Area"
                >
                  {pilotAreas.map(p => <option key={p.id} value={p.id} style={{ background: '#0b1120' }}>📍 {p.name}</option>)}
                </select>
              </div>
              <div className="brand-subtitle">AI Urban Flood Nowcasting &amp; Two-Route Safe Navigation Engine</div>
            </div>
          </div>

          <div className="system-telemetry-pills">
            <button className="telemetry-pill" onClick={() => setShowWeatherModal(true)}>
              🌤 Open-Meteo: <strong>{currentTemp}°C</strong>
            </button>
            <button
              className="telemetry-pill"
              onClick={() => { setIsSidebarOpen(true); setSidebarTab('alerts'); }}
            >
              🚨 Live Social: <strong>{totalAlerts} Alerts</strong>
            </button>
            <button className="telemetry-pill" onClick={() => setShowDemModal(true)}>
              ⛰ DEM: <strong>194m - 245m</strong>
            </button>
            <button className="telemetry-pill" onClick={() => setShowReportModal(true)}>
              ➕ Report Flood
            </button>
            <button className="telemetry-pill" onClick={() => setShowSourceModal(true)}>
              🔍 Data Status
            </button>
          </div>
        </div>

        {/* Row 2: Route Origin / Destination Input Bar */}
        <div className="route-input-row">
          <div className="location-select-box">
            <span className="loc-dot-green" />
            <div className="loc-field-wrap">
              <span className="from-to-label">START POINT (FROM)</span>
              <select
                className="location-select"
                value={fromId}
                onChange={e => { setActiveScenarioId(''); setFromId(e.target.value); }}
              >
                {allLocationOptions.map(loc => (
                  <option key={loc.id} value={loc.id}>{loc.name}</option>
                ))}
              </select>
            </div>
          </div>

          <button className="btn-swap" onClick={handleSwapPoints} title="Swap origin and destination">⇄</button>

          <div className="location-select-box">
            <span style={{ fontSize: 13 }}>📍</span>
            <div className="loc-field-wrap">
              <span className="from-to-label">DESTINATION (TO)</span>
              <select
                className="location-select"
                value={toId}
                onChange={e => { setActiveScenarioId(''); setToId(e.target.value); }}
              >
                {allLocationOptions.map(loc => (
                  <option key={loc.id} value={loc.id}>{loc.name}</option>
                ))}
              </select>
            </div>
          </div>

          <button
            className="btn-calculate"
            disabled={calculatingRoute}
            onClick={() => {
              setIsSidebarOpen(true);
              setSidebarTab('intelligence');
              computeBothRoutes(fromLoc, toLoc, timeHorizon, activePilot?.id, true);
            }}
          >
            ✨ {calculatingRoute ? 'Calculating...' : 'Calculate Both Routes'}
          </button>

          <button className="btn-clear-route" onClick={handleClearRoute} title="Clear route">✕</button>
        </div>

        {/* Row 3: Quick Scenarios Chips */}
        <div className="preset-chips-row">
          <span className="preset-label">Quick Scenarios:</span>
          {QUICK_SCENARIOS.map(sc => (
            <button
              key={sc.id}
              className={`preset-chip${activeScenarioId === sc.id ? ' active' : ''}`}
              onClick={() => handleScenarioClick(sc)}
            >
              {sc.label}
            </button>
          ))}
        </div>
      </header>

      {/* ── ROUTE MODE SWITCHER BAR ──────────────────────────────────── */}
      <div className="route-mode-switcher-bar">
        <button
          className={`route-mode-btn${routeMode === 'both' ? ' active both' : ''}`}
          onClick={() => setRouteMode('both')}
        >
          🗺 Show Both Routes (Compare)
        </button>
        <button
          className={`route-mode-btn${routeMode === 'safe' ? ' active safe' : ''}`}
          onClick={() => setRouteMode('safe')}
        >
          🟢 Safe Route Only
        </button>
        <button
          className={`route-mode-btn${routeMode === 'danger' ? ' active danger' : ''}`}
          onClick={() => setRouteMode('danger')}
        >
          🔴 Danger Route Only
        </button>
      </div>

      {/* ── LEFT FLOATING PANELS ─────────────────────────────────────── */}
      <div className="left-panel-stack">
        {/* Flood Risk Scale */}
        <div className="left-glass-card">
          <div className="left-card-header" onClick={() => setIsLegendOpen(v => !v)}>
            <span>🔵 FLOOD RISK SCALE</span>
            <span>{isLegendOpen ? '−' : '+'}</span>
          </div>
          {isLegendOpen && (
            <div style={{ padding: '8px 10px', display: 'flex', flexDirection: 'column', gap: 6, fontSize: 10.5 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', color: '#34d399' }}><span>● Safe</span><span>&lt;10 cm</span></div>
              <div style={{ display: 'flex', justifyContent: 'space-between', color: '#fcd34d' }}><span>● Low</span><span>10–25 cm</span></div>
              <div style={{ display: 'flex', justifyContent: 'space-between', color: '#fb923c' }}><span>● Moderate</span><span>25–50 cm</span></div>
              <div style={{ display: 'flex', justifyContent: 'space-between', color: '#f87171' }}><span>● High</span><span>≥50 cm</span></div>
            </div>
          )}
        </div>

        {/* Map Incident Pins */}
        <div className="left-glass-card">
          <div className="left-card-header" onClick={() => setIsPinsOpen(v => !v)}>
            <span>🗺 MAP INCIDENT PINS</span>
            <span>{isPinsOpen ? '−' : '+'}</span>
          </div>
          {isPinsOpen && (
            <div style={{ padding: '8px', display: 'flex', flexDirection: 'column', gap: 5 }}>
              <button
                className={`left-toggle-btn${showIncidentPins ? ' active' : ''}`}
                onClick={() => setShowIncidentPins(v => !v)}
              >
                <span>🚨 Live Social Blockage Pins</span>
                <span>{showIncidentPins ? '👁' : '○'}</span>
              </button>
              <button
                className={`left-toggle-btn${showMonitoredRoads ? ' active' : ''}`}
                onClick={() => setShowMonitoredRoads(v => !v)}
              >
                <span>🛣 Pilot Roads ({roads.length})</span>
                <span>{showMonitoredRoads ? '👁' : '○'}</span>
              </button>
              <button
                className={`left-toggle-btn${showDrainsLayer ? ' active' : ''}`}
                onClick={() => setShowDrainsLayer(v => !v)}
              >
                <span>〰 PWD Drains ({drains.length})</span>
                <span>{showDrainsLayer ? '👁' : '○'}</span>
              </button>
            </div>
          )}
        </div>
      </div>

      {/* ── RIGHT SIDEBAR: AI SAFE VS DANGER ROUTES ──────────────────── */}
      {!isSidebarOpen ? (
        <button
          className="btn-calculate"
          onClick={() => setIsSidebarOpen(true)}
          style={{ position: 'absolute', top: 152, right: 12, zIndex: 950 }}
        >
          ⚡ AI Safe vs Danger Routes
        </button>
      ) : (
        <aside className="ai-navigation-sidebar">
          <div className="ai-dashboard-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 0 }}>
              <div className="ai-pulse-icon">⚡</div>
              <div style={{ minWidth: 0 }}>
                <div style={{ fontSize: 12.5, fontWeight: 900, letterSpacing: '0.3px', color: '#ffffff' }}>
                  AI SAFE VS DANGER ROUTES
                </div>
                <div style={{ fontSize: 10.5, color: '#94a3b8', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                  {fromLoc.short} → {toLoc.short} ({timeHorizon.toUpperCase()})
                </div>
              </div>
            </div>
            <button className="modal-close-btn" onClick={() => setIsSidebarOpen(false)} title="Close sidebar">✕</button>
          </div>

          <div className="dashboard-tabs-bar">
            <button
              className={`tab-btn${sidebarTab === 'intelligence' ? ' active' : ''}`}
              onClick={() => setSidebarTab('intelligence')}
            >
              🗺 Route Intelligence
            </button>
            <button
              className={`tab-btn${sidebarTab === 'alerts' ? ' active' : ''}`}
              onClick={() => setSidebarTab('alerts')}
            >
              🚨 Live Social Alerts ({totalAlerts})
            </button>
            {selectedRoad && (
              <button
                className={`tab-btn${sidebarTab === 'hydraulics' ? ' active' : ''}`}
                onClick={() => setSidebarTab('hydraulics')}
              >
                ⚙ Road
              </button>
            )}
          </div>

          <div className="ai-dashboard-body">
            {/* TAB 1: ROUTE INTELLIGENCE */}
            {sidebarTab === 'intelligence' && (
              <>
                <div className="diff-card">
                  <div className="diff-card-title">
                    ⚖ HOW AI DIFFERENTIATES THE TWO ROUTES
                  </div>
                  <table className="diff-table">
                    <thead>
                      <tr>
                        <th>EVALUATION METRIC</th>
                        <th style={{ color: '#34d399' }}>🟢 ROUTE 1 (SAFE)</th>
                        <th style={{ color: '#f87171' }}>🔴 ROUTE 2 (DANGER)</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr>
                        <td style={{ color: '#cbd5e1', fontWeight: 600 }}>Water Depth</td>
                        <td style={{ fontWeight: 700, color: '#ecfdf5' }}>{safeDepthDisplay}</td>
                        <td style={{ fontWeight: 700, color: '#fecaca' }}>{dangerDepthDisplay}</td>
                      </tr>
                      <tr>
                        <td style={{ color: '#cbd5e1', fontWeight: 600 }}>DEM Elevation</td>
                        <td style={{ fontWeight: 700, color: '#ecfdf5' }}>218m – 242m (High Ridge)</td>
                        <td style={{ fontWeight: 700, color: '#fecaca' }}>194m – 198m (Sump Basin)</td>
                      </tr>
                      <tr>
                        <td style={{ color: '#cbd5e1', fontWeight: 600 }}>Stalling Risk</td>
                        <td style={{ fontWeight: 700, color: '#34d399' }}>0% (Passable)</td>
                        <td style={{ fontWeight: 700, color: '#f87171' }}>
                          {dangerObj?.status === 'HAZARDOUS' ? '95% (Critical Risk)' : '65% (Flood-Prone Zone)'}
                        </td>
                      </tr>
                      <tr>
                        <td style={{ color: '#cbd5e1', fontWeight: 600 }}>Distance &amp; ETA</td>
                        <td className="font-mono" style={{ color: '#34d399' }}>
                          {safeObj ? `${safeObj.distance_km} km · ${safeObj.estimated_duration_mins}m` : '—'}
                        </td>
                        <td className="font-mono" style={{ color: '#fca5a5' }}>
                          {dangerObj ? `${dangerObj.distance_km} km · ${dangerObj.estimated_duration_mins}m` : '—'}
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>

                {/* Route Comparison Summary */}
                {routeData && (
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                    <div style={{ padding: 10, borderRadius: 10, background: 'rgba(16,185,129,0.12)', border: '1px solid rgba(16,185,129,0.4)' }}>
                      <div style={{ fontSize: 10.5, fontWeight: 800, color: '#34d399', marginBottom: 4 }}>✓ ROUTE 1 (SAFE)</div>
                      <div style={{ fontSize: 11, color: '#e2e8f0', lineHeight: 1.4 }}>
                        {safeObj?.recommendation || 'Bypasses active underpass & low-lying bottlenecks.'}
                      </div>
                    </div>
                    <div style={{ padding: 10, borderRadius: 10, background: 'rgba(239,68,68,0.12)', border: '1px solid rgba(239,68,68,0.4)' }}>
                      <div style={{ fontSize: 10.5, fontWeight: 800, color: '#f87171', marginBottom: 4 }}>⚠ ROUTE 2 (DANGER)</div>
                      <div style={{ fontSize: 11, color: '#fecaca', lineHeight: 1.4 }}>
                        {dangerObj?.hazards?.[0]?.warning || 'Passes low-lying sump corridor with high waterlogging risk.'}
                      </div>
                    </div>
                  </div>
                )}

                {showTurnByTurn && routeData && (
                  <div style={{ padding: 10, borderRadius: 10, background: 'rgba(15,23,42,0.85)', border: '1px solid rgba(56,189,248,0.28)' }}>
                    <div style={{ fontSize: 10.5, fontWeight: 800, color: '#38bdf8', marginBottom: 6 }}>
                      🧭 TURN-BY-TURN SAFE CORRIDOR
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 6, fontSize: 11, color: '#cbd5e1' }}>
                      <div>1. Depart <b style={{ color: '#fff' }}>{fromLoc.name}</b> via higher-elevation arterial road.</div>
                      {(safeObj?.segments_used || []).map((seg, i) => (
                        <div key={i}>{i + 2}. Continue along <b style={{ color: '#34d399' }}>{seg}</b> (Drainage Clear).</div>
                      ))}
                      <div>{(safeObj?.segments_used?.length || 0) + 2}. Arrive safely at <b style={{ color: '#fff' }}>{toLoc.name}</b>.</div>
                    </div>
                  </div>
                )}
              </>
            )}

            {/* TAB 2: LIVE SOCIAL ALERTS */}
            {sidebarTab === 'alerts' && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {reports.map(rp => (
                  <div key={rp.id} style={{ padding: 10, borderRadius: 10, background: 'rgba(15,23,42,0.85)', border: '1px solid rgba(148,163,184,0.2)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                      <span style={{ fontSize: 10, fontWeight: 800, color: '#38bdf8' }}>{rp.category}</span>
                      <RiskBadge level={rp.severity} />
                    </div>
                    <div style={{ fontSize: 11.5, color: '#f8fafc', marginBottom: 6 }}>{rp.description}</div>
                    <button
                      className="btn btn-outline"
                      style={{ padding: '3px 8px', fontSize: 10 }}
                      onClick={() => mapInstance.current?.flyTo([rp.latitude, rp.longitude], 15)}
                    >
                      📍 Locate on Map
                    </button>
                  </div>
                ))}
                {hotspots.map(h => (
                  <div key={h.id} style={{ padding: 10, borderRadius: 10, background: 'rgba(127,29,29,0.22)', border: '1px solid rgba(239,68,68,0.35)' }}>
                    <div style={{ fontSize: 10.5, fontWeight: 800, color: '#fca5a5', marginBottom: 2 }}>⚠ HISTORICAL HOTSPOT</div>
                    <div style={{ fontSize: 12, fontWeight: 700, color: '#fff' }}>{h.location}</div>
                    <div style={{ fontSize: 11, color: '#cbd5e1', margin: '4px 0' }}>{h.description}</div>
                    <button
                      className="btn btn-outline"
                      style={{ padding: '3px 8px', fontSize: 10 }}
                      onClick={() => mapInstance.current?.flyTo([h.latitude, h.longitude], 15)}
                    >
                      📍 Fly to Hotspot
                    </button>
                  </div>
                ))}
              </div>
            )}

            {/* TAB 3: CLICKED ROAD HYDRAULICS */}
            {sidebarTab === 'hydraulics' && selectedRoad && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                <div style={{ padding: 10, borderRadius: 10, background: 'rgba(15,23,42,0.9)', border: '1px solid rgba(56,189,248,0.3)' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span className="font-mono" style={{ fontSize: 10, color: '#38bdf8' }}>{selectedRoad.road_id}</span>
                    <RiskBadge level={selectedRoad.forecast_series?.[timeHorizon]?.risk_level || selectedRoad.current_risk_level} />
                  </div>
                  <div style={{ fontSize: 13, fontWeight: 800, color: '#fff', marginTop: 3 }}>{selectedRoad.name}</div>
                  <div style={{ fontSize: 10.5, color: '#94a3b8' }}>
                    Elev: {selectedRoad.elevation} m | Blockage: {selectedRoad.blockage_percentage}% | Pump: {selectedRoad.pump_capacity_lps} L/s
                  </div>
                </div>
                <div style={{ height: 150, background: 'rgba(15,23,42,0.85)', borderRadius: 10, padding: 8 }}>
                  <canvas ref={chartRef} />
                </div>
                {roadExplanation?.explanation?.summary && (
                  <div style={{ fontSize: 11, color: '#cbd5e1', lineHeight: 1.5, padding: 10, borderRadius: 9, background: 'rgba(30,58,138,0.22)', border: '1px solid rgba(59,130,246,0.35)' }}>
                    {roadExplanation.explanation.summary}
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="ai-dashboard-footer">
            <button
              className="btn-start-nav"
              onClick={() => {
                setSidebarTab('intelligence');
                setShowTurnByTurn(v => !v);
              }}
            >
              🧭 {showTurnByTurn ? 'Hide Turn-by-Turn Steps' : 'Start Turn-by-Turn Navigation'}
            </button>
          </div>
        </aside>
      )}

      {/* ── BOTTOM FLOATING NOWCAST PANEL ────────────────────────────── */}
      <div className="bottom-nowcast-panel">
        <div className="rainfall-alert-strip">
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <span>🌧 RAINFALL RATE: <strong className="font-mono" style={{ color: '#38bdf8' }}>{currentRain} mm/hr</strong></span>
            <span className="badge badge-moderate">{rainfallStatusLabel}</span>
          </div>
          <div style={{ color: '#cbd5e1', display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
            <span>🛰 <strong>Open-Meteo Live:</strong> Real-time satellite &amp; radar synchronized for Delhi NCT.</span>
            <button
              onClick={() => setShowWeatherModal(true)}
              style={{ background: 'none', border: 'none', color: '#38bdf8', fontWeight: 700, cursor: 'pointer', padding: 0 }}
            >
              ✨ Open-Meteo Hourly Hydro-Model
            </button>
          </div>
        </div>

        <div className="time-slider-controller">
          <button className="play-pause-btn" onClick={() => setIsPlaying(v => !v)}>
            {isPlaying ? '⏸ PAUSE' : '▶ PLAY'}
          </button>

          <div className="time-steps-track">
            {TIME_STEPS.map((st, idx) => (
              <button
                key={st.id}
                className={`time-step-btn${timeHorizon === st.id ? ' active' : ''}`}
                onClick={() => { setIsPlaying(false); setTimeHorizon(st.id); }}
              >
                <div className="step-dot-wrap">
                  {idx < TIME_STEPS.length - 1 && <div className="step-line" />}
                  <div className={`step-dot${timeHorizon === st.id ? ' active-dot' : ''}`} />
                </div>
                <span className="step-label">{st.label}</span>
                <span className="step-sub">{st.sub}</span>
              </button>
            ))}
          </div>

          <div style={{ padding: '4px 10px', borderRadius: 8, background: 'rgba(15,23,42,0.9)', border: '1px solid rgba(56,189,248,0.25)', textAlign: 'right', flexShrink: 0 }}>
            <div style={{ fontSize: 8.5, color: '#64748b', fontWeight: 700 }}>FORECAST TIMESTEP</div>
            <div className="font-mono" style={{ fontSize: 10.5, fontWeight: 800, color: '#38bdf8' }}>
              {timeHorizon === 'now' ? 'REAL-TIME' : `+${timeHorizon.toUpperCase()}`}
            </div>
          </div>
        </div>
      </div>

      {/* ── MODALS ───────────────────────────────────────────────────── */}
      {showWeatherModal && (
        <div className="modal-overlay" onClick={e => e.target === e.currentTarget && setShowWeatherModal(false)}>
          <div className="modal-box" style={{ maxWidth: 680 }}>
            <div className="modal-header">
              <div>
                <div style={{ fontWeight: 800, fontSize: 15, color: '#fff' }}>🌤 Open-Meteo Live Weather &amp; Hourly Hydro-Model</div>
                <div style={{ fontSize: 11, color: '#94a3b8' }}>Live precipitation &amp; temperature forecast for {activePilot?.name || 'Delhi NCT'}</div>
              </div>
              <button className="modal-close-btn" onClick={() => setShowWeatherModal(false)}>✕</button>
            </div>
            <div className="modal-body">
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 10, marginBottom: 14 }}>
                <div style={{ padding: 12, borderRadius: 10, background: '#11182c', border: '1px solid rgba(56,189,248,0.25)' }}>
                  <div style={{ fontSize: 10, color: '#94a3b8' }}>Temperature</div>
                  <div className="font-mono" style={{ fontSize: 18, fontWeight: 800, color: '#38bdf8' }}>{currentTemp}°C</div>
                </div>
                <div style={{ padding: 12, borderRadius: 10, background: '#11182c', border: '1px solid rgba(56,189,248,0.25)' }}>
                  <div style={{ fontSize: 10, color: '#94a3b8' }}>Rain Intensity</div>
                  <div className="font-mono" style={{ fontSize: 18, fontWeight: 800, color: '#34d399' }}>{currentRain} mm/h</div>
                </div>
                <div style={{ padding: 12, borderRadius: 10, background: '#11182c', border: '1px solid rgba(56,189,248,0.25)' }}>
                  <div style={{ fontSize: 10, color: '#94a3b8' }}>Data Provenance</div>
                  <div style={{ marginTop: 4 }}><StatusBadge status={weather?.data_status || 'REAL'} /></div>
                </div>
              </div>
              <div style={{ display: 'flex', gap: 8, overflowX: 'auto', paddingBottom: 6 }}>
                {(forecastWeather?.hourly_forecast || []).slice(0, 12).map((h, i) => (
                  <div key={i} style={{ minWidth: 84, padding: 10, borderRadius: 10, background: '#11182c', border: '1px solid rgba(148,163,184,0.2)', textAlign: 'center' }}>
                    <div className="font-mono" style={{ fontSize: 10, color: '#94a3b8' }}>{h.time_label || h.timestamp?.slice(11, 16) || `+${i}h`}</div>
                    <div className="font-mono" style={{ fontSize: 13, fontWeight: 800, color: '#38bdf8', margin: '4px 0' }}>{h.rainfall_mm ?? h.precipitation_mm ?? 0} mm</div>
                    <div style={{ fontSize: 10, color: '#cbd5e1' }}>{h.rainfall_probability ?? h.precipitation_probability_pct ?? 0}% prob</div>
                  </div>
                ))}
              </div>
            </div>
            <div className="modal-footer">
              <button className="btn btn-primary" onClick={() => setShowWeatherModal(false)}>Close</button>
            </div>
          </div>
        </div>
      )}

      {showDemModal && (
        <div className="modal-overlay" onClick={e => e.target === e.currentTarget && setShowDemModal(false)}>
          <div className="modal-box" style={{ maxWidth: 680 }}>
            <div className="modal-header">
              <div>
                <div style={{ fontWeight: 800, fontSize: 15, color: '#fff' }}>⛰ Copernicus DEM GLO-30 Terrain Vulnerability</div>
                <div style={{ fontSize: 11, color: '#94a3b8' }}>30m resolution elevation &amp; low-lying sump classification</div>
              </div>
              <button className="modal-close-btn" onClick={() => setShowDemModal(false)}>✕</button>
            </div>
            <div className="modal-body" style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {DEM_ZONES.map((z, i) => (
                <div key={i} style={{ padding: 12, borderRadius: 10, background: '#11182c', border: '1px solid rgba(148,163,184,0.2)' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <strong style={{ fontSize: 12.5, color: '#fff' }}>{z.name}</strong>
                    <span className="font-mono" style={{ fontSize: 11, color: '#38bdf8' }}>{z.range}</span>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11, color: '#94a3b8', marginTop: 4 }}>
                    <span>Soil: {z.soil}</span>
                    <span style={{ color: '#fcd34d', fontWeight: 700 }}>{z.vuln}</span>
                  </div>
                </div>
              ))}
            </div>
            <div className="modal-footer">
              <button className="btn btn-primary" onClick={() => setShowDemModal(false)}>Close DEM</button>
            </div>
          </div>
        </div>
      )}

      {showReportModal && (
        <CitizenReportModal
          activePilot={activePilot}
          onClose={() => setShowReportModal(false)}
          onSubmitted={async () => {
            if (activePilot) await loadPilotLayers(activePilot.id);
            setShowReportModal(false);
          }}
        />
      )}

      {showSourceModal && (
        <DataSourceModal onClose={() => setShowSourceModal(false)} />
      )}
    </div>
  );
}

function CitizenReportModal({ activePilot, onClose, onSubmitted }) {
  const [description, setDescription] = useState('');
  const [category, setCategory] = useState('WATERLOGGING');
  const [severity, setSeverity] = useState('MEDIUM');
  const [lat, setLat] = useState(activePilot?.center_lat || 28.6315);
  const [lon, setLon] = useState(activePilot?.center_lon || 77.2167);
  const [gpsStatus, setGpsStatus] = useState('IDLE');
  const [submitting, setSubmitting] = useState(false);

  const detectGps = () => {
    if (!('geolocation' in navigator)) return;
    setGpsStatus('FETCHING');
    navigator.geolocation.getCurrentPosition(
      pos => {
        setLat(parseFloat(pos.coords.latitude.toFixed(5)));
        setLon(parseFloat(pos.coords.longitude.toFixed(5)));
        setGpsStatus('SUCCESS');
      },
      () => setGpsStatus('FAILED'),
      { timeout: 6000 }
    );
  };

  const handleSubmit = async e => {
    e.preventDefault();
    if (!description.trim()) return;
    setSubmitting(true);
    try {
      await fetch(`${API_BASE}/citizen-reports/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ description, category, severity, latitude: lat, longitude: lon }),
      });
      onSubmitted();
    } catch (err) { console.error(err); }
    setSubmitting(false);
  };

  return (
    <div className="modal-overlay" onClick={e => e.target === e.currentTarget && onClose()}>
      <div className="modal-box" style={{ maxWidth: 500 }}>
        <div className="modal-header">
          <div>
            <div style={{ fontWeight: 800, fontSize: 15, color: '#fff' }}>🚨 Citizen Flood Report</div>
            <div style={{ fontSize: 11, color: '#94a3b8' }}>Browser GPS auto-detected — no manual entry needed</div>
          </div>
          <button className="modal-close-btn" onClick={onClose}>✕</button>
        </div>
        <form onSubmit={handleSubmit}>
          <div className="modal-body" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div>
              <label className="form-label">Incident Category</label>
              <select className="form-select" value={category} onChange={e => setCategory(e.target.value)}>
                <option value="WATERLOGGING">Road Waterlogging / Submerged</option>
                <option value="DRAIN_CLOGGED">Drain Clogged / Overflowing</option>
                <option value="OPEN_MANHOLE">Open / Dangerous Manhole</option>
                <option value="PUMP_FAILURE">Sump / Pump Station Failure</option>
                <option value="ROAD_DAMAGE">Road Damage / Potholes</option>
                <option value="OTHER">Other Drainage Incident</option>
              </select>
            </div>
            <div>
              <label className="form-label">Severity</label>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4,1fr)', gap: 6 }}>
                {['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'].map(s => (
                  <button
                    key={s}
                    type="button"
                    className="btn"
                    style={{
                      justifyContent: 'center',
                      background: severity === s ? '#2563eb' : '#182132',
                      color: severity === s ? '#fff' : '#cbd5e1',
                      borderColor: 'rgba(148,163,184,0.25)',
                    }}
                    onClick={() => setSeverity(s)}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
            <div>
              <label className="form-label">Description</label>
              <textarea
                className="form-textarea"
                rows={3}
                placeholder='e.g. "Road is heavily waterlogged and bikes cannot pass."'
                value={description}
                onChange={e => setDescription(e.target.value)}
                required
              />
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: 10, borderRadius: 10, background: '#11182c', border: '1px solid rgba(148,163,184,0.2)' }}>
              <div>
                <div style={{ fontSize: 11, fontWeight: 700, color: '#cbd5e1' }}>
                  {gpsStatus === 'SUCCESS' ? '📍 GPS Locked' : gpsStatus === 'FETCHING' ? '📡 Detecting...' : '📌 Pilot Center'}
                </div>
                <div className="font-mono" style={{ fontSize: 11, color: '#94a3b8' }}>Lat: {lat} · Lon: {lon}</div>
              </div>
              <button type="button" className="btn btn-outline" onClick={detectGps}>📍 Detect GPS</button>
            </div>
          </div>
          <div className="modal-footer">
            <button type="button" className="btn btn-outline" onClick={onClose}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? 'Submitting...' : 'Submit Report'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

function DataSourceModal({ onClose }) {
  const sources = [
    ['Meteorology & Rainfall', 'Open-Meteo Weather REST API', 'REAL', 'Hourly precipitation intensity, temperature & probability'],
    ['Drainage Network', 'Delhi Drainage Master Plan / PWD', 'REAL', 'Major outfall drains & road cross-sections'],
    ['Terrain & Elevation', 'Copernicus DEM GLO-30', 'DERIVED', '30m resolution elevation & terrain slope'],
    ['Hydraulic Engine', 'Rational Runoff + Manning Flow', 'DERIVED', '0–3h water depth & discharge simulation'],
    ['ML Flood Risk Model', 'Random Forest Classifier', 'SYNTHETIC', 'Prototype model — depends on labelled historical flood data'],
    ['Citizen Reports', 'Browser GPS + Keyword NLP', 'REAL', 'Supporting ground-truth flood alerts'],
  ];

  return (
    <div className="modal-overlay" onClick={e => e.target === e.currentTarget && onClose()}>
      <div className="modal-box" style={{ maxWidth: 720 }}>
        <div className="modal-header">
          <div>
            <div style={{ fontWeight: 800, fontSize: 15, color: '#fff' }}>🔍 Data Provenance &amp; Transparency Matrix</div>
            <div style={{ fontSize: 11, color: '#94a3b8' }}>Distinguishing Real, Derived, and Prototype Synthetic components</div>
          </div>
          <button className="modal-close-btn" onClick={onClose}>✕</button>
        </div>
        <div className="modal-body">
          <table className="diff-table">
            <thead>
              <tr><th>Layer</th><th>Source</th><th>Status</th><th>Notes</th></tr>
            </thead>
            <tbody>
              {sources.map(([l, s, st, d], i) => (
                <tr key={i}>
                  <td style={{ fontWeight: 700 }}>{l}</td>
                  <td style={{ color: '#38bdf8' }}>{s}</td>
                  <td><StatusBadge status={st} /></td>
                  <td style={{ color: '#cbd5e1' }}>{d}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="modal-footer">
          <button className="btn btn-primary" onClick={onClose}>Close</button>
        </div>
      </div>
    </div>
  );
}

ReactDOM.createRoot(document.getElementById('root')).render(<App />);
