import { useState } from 'react';
import { Alert, Box, Chip, Stack, Typography } from '@mui/material';
import 'leaflet/dist/leaflet.css';
import { CircleMarker, MapContainer, Popup, TileLayer } from 'react-leaflet';
import { useTranslation } from 'react-i18next';

import type { HotspotClusterItem, HotspotStatusScope } from '../types/analytics';

const DEFAULT_TILE_URL =
  import.meta.env.VITE_MAP_TILE_URL?.trim() ||
  'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
const DEFAULT_ATTRIBUTION =
  import.meta.env.VITE_MAP_ATTRIBUTION?.trim() || '&copy; OpenStreetMap contributors';

const DEFAULT_CENTER: [number, number] = [17.385, 78.4867];

interface HotspotMapProps {
  clusters: HotspotClusterItem[];
  statusScope: HotspotStatusScope;
}

export function HotspotMap({ clusters, statusScope }: HotspotMapProps) {
  const { t } = useTranslation();
  const [tileUnavailable, setTileUnavailable] = useState(false);

  const mapCenter: [number, number] =
    clusters.length > 0
      ? [clusters[0].centroid_latitude, clusters[0].centroid_longitude]
      : DEFAULT_CENTER;

  return (
    <Stack spacing={1.5}>
      {tileUnavailable && (
        <Alert severity="info">{t('citizen.map.tilesUnavailable')}</Alert>
      )}

      <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap', alignItems: 'center' }}>
        <Chip
          size="small"
          sx={{ bgcolor: '#DC2626', color: '#FFFFFF', fontWeight: 600 }}
          label={t('admin.hotspots.legendActive')}
        />
        <Chip
          size="small"
          sx={{ bgcolor: '#15803D', color: '#FFFFFF', fontWeight: 600 }}
          label={t('admin.hotspots.legendResolved')}
        />
        <Typography variant="caption" color="text.secondary">
          {t('admin.hotspots.privacyMapCaption')}
        </Typography>
      </Stack>

      <Box
        sx={{
          height: { xs: 320, sm: 420 },
          width: '100%',
          borderRadius: 2,
          overflow: 'hidden',
          border: '1px solid',
          borderColor: 'divider',
          bgcolor: '#E2E8F0',
        }}
      >
        <MapContainer
          center={mapCenter}
          zoom={12}
          scrollWheelZoom
          style={{ height: '100%', width: '100%' }}
        >
          <TileLayer
            attribution={DEFAULT_ATTRIBUTION}
            url={DEFAULT_TILE_URL}
            eventHandlers={{
              tileload: () => setTileUnavailable(false),
              tileerror: () => setTileUnavailable(true),
            }}
          />
          {clusters.map((cluster) => {
            const isResolvedDominant =
              statusScope === 'resolved' ||
              (cluster.active_count === 0 && cluster.resolved_count > 0);
            const color = isResolvedDominant ? '#15803D' : '#DC2626';
            const radius = Math.min(34, Math.max(12, 10 + Math.sqrt(cluster.complaint_count) * 4));

            return (
              <CircleMarker
                key={cluster.cluster_id}
                center={[cluster.centroid_latitude, cluster.centroid_longitude]}
                radius={radius}
                pathOptions={{
                  color,
                  fillColor: color,
                  fillOpacity: 0.45,
                  weight: 2,
                }}
              >
                <Popup>
                  <Stack spacing={0.5} sx={{ minWidth: 185 }}>
                    <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                      {t('admin.hotspots.clusterPopupTitle', { id: cluster.cluster_id })}
                    </Typography>
                    <Typography variant="body2">
                      {t('admin.hotspots.popupTotal', { count: cluster.complaint_count })}
                    </Typography>
                    <Typography variant="body2">
                      {t('admin.hotspots.popupActive', { count: cluster.active_count })}
                    </Typography>
                    <Typography variant="body2">
                      {t('admin.hotspots.popupResolved', { count: cluster.resolved_count })}
                    </Typography>
                    <Typography variant="body2">
                      {t('admin.hotspots.popupOverdue', { count: cluster.overdue_count })}
                    </Typography>
                    {cluster.dominant_category_name && (
                      <Typography variant="caption" color="text.secondary">
                        {t('admin.hotspots.popupCategory', {
                          category: cluster.dominant_category_name,
                        })}
                      </Typography>
                    )}
                    <Typography variant="caption" color="text.secondary">
                      {t('admin.hotspots.popupGrid', { meters: cluster.grid_size_meters })}
                    </Typography>
                  </Stack>
                </Popup>
              </CircleMarker>
            );
          })}
        </MapContainer>
      </Box>
    </Stack>
  );
}
