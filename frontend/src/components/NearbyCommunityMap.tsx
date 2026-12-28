import { useState } from 'react';
import ThumbUpAltIcon from '@mui/icons-material/ThumbUpAlt';
import ThumbUpOffAltIcon from '@mui/icons-material/ThumbUpOffAlt';
import { Alert, Box, Button, Chip, Stack, Typography } from '@mui/material';
import L from 'leaflet';
import markerIcon2x from 'leaflet/dist/images/marker-icon-2x.png';
import markerIcon from 'leaflet/dist/images/marker-icon.png';
import markerShadow from 'leaflet/dist/images/marker-shadow.png';
import 'leaflet/dist/leaflet.css';
import { MapContainer, Marker, Popup, TileLayer } from 'react-leaflet';
import { useTranslation } from 'react-i18next';

import { ComplaintStatusChip } from './ComplaintStatusChip';
import type { NearbyCommunityIssue } from '../types/complaints';

const COMMUNITY_MARKER_ICON = L.icon({
  iconRetinaUrl: markerIcon2x,
  iconUrl: markerIcon,
  shadowUrl: markerShadow,
  iconSize: [25, 41],
  iconAnchor: [12, 41],
  popupAnchor: [1, -34],
  shadowSize: [41, 41],
});

const DEFAULT_TILE_URL =
  import.meta.env.VITE_MAP_TILE_URL?.trim() ||
  'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
const DEFAULT_ATTRIBUTION =
  import.meta.env.VITE_MAP_ATTRIBUTION?.trim() || '&copy; OpenStreetMap contributors';

interface NearbyCommunityMapProps {
  center: [number, number];
  issues: NearbyCommunityIssue[];
  busyComplaintId: string | null;
  onToggleSupport: (issue: NearbyCommunityIssue) => void;
}

export function NearbyCommunityMap({
  center,
  issues,
  busyComplaintId,
  onToggleSupport,
}: NearbyCommunityMapProps) {
  const { t } = useTranslation();
  const [tileUnavailable, setTileUnavailable] = useState(false);

  return (
    <Stack spacing={1.5}>
      {tileUnavailable && (
        <Alert severity="info">{t('citizen.map.tilesUnavailable')}</Alert>
      )}
      <Box
        sx={{
          height: { xs: 300, sm: 380 },
          width: '100%',
          borderRadius: 2,
          overflow: 'hidden',
          border: '1px solid',
          borderColor: 'divider',
          bgcolor: '#E2E8F0',
        }}
      >
        <MapContainer
          center={center}
          zoom={14}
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
          {issues.map((issue) => (
            <Marker
              key={issue.complaint_id}
              position={[issue.coarse_latitude, issue.coarse_longitude]}
              icon={COMMUNITY_MARKER_ICON}
            >
              <Popup>
                <Stack spacing={1} sx={{ minWidth: 190 }}>
                  <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                    {issue.category_name}
                  </Typography>
                  <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
                    <ComplaintStatusChip status={issue.status} />
                    <Chip size="small" label={`${issue.distance_meters} m`} variant="outlined" />
                  </Stack>
                  <Typography variant="caption" color="text.secondary">
                    {issue.approx_area_label}
                  </Typography>
                  <Typography variant="caption">
                    {t('citizen.supportCountLabel', { count: issue.support_count })}
                  </Typography>
                  {issue.is_own_complaint ? (
                    <Chip size="small" label={t('citizen.yourOwnReport')} />
                  ) : (
                    <Button
                      type="button"
                      size="small"
                      variant={issue.viewer_has_supported ? 'contained' : 'outlined'}
                      startIcon={
                        issue.viewer_has_supported ? (
                          <ThumbUpAltIcon />
                        ) : (
                          <ThumbUpOffAltIcon />
                        )
                      }
                      disabled={
                        (!issue.can_support && !issue.viewer_has_supported) ||
                        busyComplaintId === issue.complaint_id
                      }
                      onClick={() => onToggleSupport(issue)}
                    >
                      {issue.viewer_has_supported
                        ? t('citizen.withdrawSupport')
                        : t('citizen.supportIssue')}
                    </Button>
                  )}
                </Stack>
              </Popup>
            </Marker>
          ))}
        </MapContainer>
      </Box>
    </Stack>
  );
}
