import { useEffect, useMemo, useState } from 'react';
import GpsFixedIcon from '@mui/icons-material/GpsFixed';
import LocationOnOutlinedIcon from '@mui/icons-material/LocationOnOutlined';
import MyLocationIcon from '@mui/icons-material/MyLocation';
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import L from 'leaflet';
import markerIcon2x from 'leaflet/dist/images/marker-icon-2x.png';
import markerIcon from 'leaflet/dist/images/marker-icon.png';
import markerShadow from 'leaflet/dist/images/marker-shadow.png';
import 'leaflet/dist/leaflet.css';
import { MapContainer, Marker, TileLayer, useMap, useMapEvents } from 'react-leaflet';
import { useTranslation } from 'react-i18next';

import { DEFAULT_MAP_CENTER } from '../types/complaints';

// Bundle Leaflet default marker assets locally instead of fetching external icon URLs.
const DEFAULT_MARKER_ICON = L.icon({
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

// Bundled marker asset configuration above; fallback center comes from types/complaints.ts

interface MapViewportUpdaterProps {
  center: [number, number];
}

function MapViewportUpdater({ center }: MapViewportUpdaterProps) {
  const map = useMap();
  useEffect(() => {
    map.setView(center, map.getZoom());
  }, [center, map]);
  return null;
}

interface MapClickHandlerProps {
  onSelect: (lat: number, lon: number) => void;
}

function MapClickHandler({ onSelect }: MapClickHandlerProps) {
  useMapEvents({
    click(event) {
      onSelect(
        Number(event.latlng.lat.toFixed(6)),
        Number(event.latlng.lng.toFixed(6)),
      );
    },
  });
  return null;
}

interface LocationPickerMapProps {
  latitude: number | null;
  longitude: number | null;
  confirmed: boolean;
  onChange: (lat: number, lon: number) => void;
  onConfirmChange: (confirmed: boolean) => void;
}

export function LocationPickerMap({
  latitude,
  longitude,
  confirmed,
  onChange,
  onConfirmChange,
}: LocationPickerMapProps) {
  const { t } = useTranslation();
  const [locating, setLocating] = useState(false);
  const [geoMessage, setGeoMessage] = useState<{
    severity: 'info' | 'warning' | 'error';
    text: string;
  } | null>(null);
  const [tileUnavailable, setTileUnavailable] = useState(false);

  const hasCoordinates =
    latitude !== null &&
    longitude !== null &&
    Number.isFinite(latitude) &&
    Number.isFinite(longitude);

  const mapCenter: [number, number] = useMemo(
    () => (hasCoordinates ? [latitude, longitude] : DEFAULT_MAP_CENTER),
    [hasCoordinates, latitude, longitude],
  );

  const handleUseMyLocation = () => {
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      setGeoMessage({
        severity: 'warning',
        text: t('citizen.map.geolocationUnsupported'),
      });
      return;
    }

    setLocating(true);
    setGeoMessage(null);

    navigator.geolocation.getCurrentPosition(
      (position) => {
        const nextLat = Number(position.coords.latitude.toFixed(6));
        const nextLon = Number(position.coords.longitude.toFixed(6));
        onChange(nextLat, nextLon);
        onConfirmChange(false);
        setLocating(false);
      },
      (error) => {
        setLocating(false);
        if (error.code === error.PERMISSION_DENIED) {
          setGeoMessage({
            severity: 'warning',
            text: t('citizen.map.geolocationDenied'),
          });
        } else {
          setGeoMessage({
            severity: 'warning',
            text: t('citizen.map.geolocationFailed'),
          });
        }
      },
      {
        enableHighAccuracy: true,
        timeout: 10000,
        maximumAge: 0,
      },
    );
  };

  const handleManualInput = (nextLatStr: string, nextLonStr: string) => {
    const parsedLat = Number(nextLatStr);
    const parsedLon = Number(nextLonStr);
    if (
      Number.isFinite(parsedLat) &&
      Number.isFinite(parsedLon) &&
      parsedLat >= -90 &&
      parsedLat <= 90 &&
      parsedLon >= -180 &&
      parsedLon <= 180
    ) {
      onChange(Number(parsedLat.toFixed(6)), Number(parsedLon.toFixed(6)));
      onConfirmChange(false);
    }
  };

  return (
    <Stack spacing={2}>
      <Stack
        direction={{ xs: 'column', sm: 'row' }}
        spacing={1.5}
        sx={{ alignItems: { xs: 'stretch', sm: 'center' }, justifyContent: 'space-between' }}
      >
        <Button
          type="button"
          variant="outlined"
          startIcon={locating ? <CircularProgress size={18} /> : <MyLocationIcon />}
          onClick={handleUseMyLocation}
          disabled={locating}
          sx={{ minHeight: 44 }}
        >
          {locating ? t('citizen.map.locating') : t('citizen.map.useMyLocation')}
        </Button>

        <Button
          type="button"
          variant={confirmed ? 'contained' : 'outlined'}
          color={confirmed ? 'success' : 'primary'}
          startIcon={<GpsFixedIcon />}
          disabled={!hasCoordinates}
          onClick={() => onConfirmChange(!confirmed)}
          sx={{ minHeight: 44 }}
        >
          {confirmed ? t('citizen.map.locationConfirmed') : t('citizen.map.confirmLocation')}
        </Button>
      </Stack>

      <Typography variant="caption" color="text.secondary">
        {t('citizen.map.httpsGuidance')}
      </Typography>

      {geoMessage && (
        <Alert severity={geoMessage.severity} onClose={() => setGeoMessage(null)}>
          {geoMessage.text}
        </Alert>
      )}

      {tileUnavailable && (
        <Alert severity="info">
          {t('citizen.map.tilesUnavailable')}
        </Alert>
      )}

      <Box
        sx={{
          height: { xs: 260, sm: 320 },
          width: '100%',
          borderRadius: 2,
          overflow: 'hidden',
          border: '1px solid',
          borderColor: confirmed ? 'success.main' : 'divider',
          bgcolor: '#E2E8F0',
          position: 'relative',
        }}
      >
        <MapContainer
          center={mapCenter}
          zoom={hasCoordinates ? 16 : 13}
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
          <MapViewportUpdater center={mapCenter} />
          <MapClickHandler
            onSelect={(lat, lon) => {
              onChange(lat, lon);
              onConfirmChange(false);
            }}
          />
          {hasCoordinates && (
            <Marker
              position={[latitude, longitude]}
              icon={DEFAULT_MARKER_ICON}
              draggable
              eventHandlers={{
                dragend(event) {
                  const marker = event.target as L.Marker;
                  const pos = marker.getLatLng();
                  onChange(Number(pos.lat.toFixed(6)), Number(pos.lng.toFixed(6)));
                  onConfirmChange(false);
                },
              }}
            />
          )}
        </MapContainer>
      </Box>

      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5}>
        <TextField
          label={t('citizen.map.latitudeLabel')}
          type="number"
          size="small"
          fullWidth
          value={latitude ?? ''}
          slotProps={{ htmlInput: { step: '0.000001', min: -90, max: 90 } }}
          onChange={(e) => {
            const val = e.target.value;
            if (val !== '') {
              handleManualInput(val, String(longitude ?? DEFAULT_MAP_CENTER[1]));
            }
          }}
        />
        <TextField
          label={t('citizen.map.longitudeLabel')}
          type="number"
          size="small"
          fullWidth
          value={longitude ?? ''}
          slotProps={{ htmlInput: { step: '0.000001', min: -180, max: 180 } }}
          onChange={(e) => {
            const val = e.target.value;
            if (val !== '') {
              handleManualInput(String(latitude ?? DEFAULT_MAP_CENTER[0]), val);
            }
          }}
        />
      </Stack>

      <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
        <LocationOnOutlinedIcon fontSize="small" color={hasCoordinates ? 'primary' : 'disabled'} />
        <Typography variant="body2" color="text.secondary">
          {hasCoordinates
            ? t('citizen.map.selectedCoords', {
                lat: latitude.toFixed(5),
                lon: longitude.toFixed(5),
              })
            : t('citizen.map.tapToSelect')}
        </Typography>
      </Stack>
    </Stack>
  );
}
