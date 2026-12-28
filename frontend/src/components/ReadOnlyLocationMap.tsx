import { useState } from 'react';
import { Alert, Box, Stack, Typography } from '@mui/material';
import L from 'leaflet';
import markerIcon2x from 'leaflet/dist/images/marker-icon-2x.png';
import markerIcon from 'leaflet/dist/images/marker-icon.png';
import markerShadow from 'leaflet/dist/images/marker-shadow.png';
import 'leaflet/dist/leaflet.css';
import { MapContainer, Marker, TileLayer } from 'react-leaflet';
import { useTranslation } from 'react-i18next';

const PIN_ICON = L.icon({
  iconRetinaUrl: markerIcon2x,
  iconUrl: markerIcon,
  shadowUrl: markerShadow,
  iconSize: [25, 41],
  iconAnchor: [12, 41],
  popupAnchor: [1, -34],
  shadowSize: [41, 41],
});

const TILE_URL =
  import.meta.env.VITE_MAP_TILE_URL?.trim() ||
  'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
const ATTRIBUTION =
  import.meta.env.VITE_MAP_ATTRIBUTION?.trim() || '&copy; OpenStreetMap contributors';

interface ReadOnlyLocationMapProps {
  latitude: number;
  longitude: number;
  height?: number;
}

export function ReadOnlyLocationMap({
  latitude,
  longitude,
  height = 240,
}: ReadOnlyLocationMapProps) {
  const { t } = useTranslation();
  const [tileUnavailable, setTileUnavailable] = useState(false);

  return (
    <Stack spacing={1}>
      {tileUnavailable && (
        <Alert severity="info">{t('citizen.map.tilesUnavailable')}</Alert>
      )}
      <Box
        sx={{
          height,
          width: '100%',
          borderRadius: 2,
          overflow: 'hidden',
          border: '1px solid',
          borderColor: 'divider',
          bgcolor: '#E2E8F0',
        }}
      >
        <MapContainer
          center={[latitude, longitude]}
          zoom={16}
          scrollWheelZoom={false}
          style={{ height: '100%', width: '100%' }}
        >
          <TileLayer
            attribution={ATTRIBUTION}
            url={TILE_URL}
            eventHandlers={{
              tileload: () => setTileUnavailable(false),
              tileerror: () => setTileUnavailable(true),
            }}
          />
          <Marker position={[latitude, longitude]} icon={PIN_ICON} />
        </MapContainer>
      </Box>
      <Typography variant="caption" color="text.secondary">
        {latitude.toFixed(5)}, {longitude.toFixed(5)}
      </Typography>
    </Stack>
  );
}
