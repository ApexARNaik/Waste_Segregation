import React, { useEffect, useState } from 'react';
import { AlertTriangle, ImageOff, RefreshCw } from 'lucide-react';

/**
 * Reusable authenticated image loader for protected /api/admin/images/* endpoints.
 * Fetches image bytes with Bearer Authorization, converts to Blob + Object URL,
 * revokes unused Object URLs on cleanup, supports fallbackSrc (e.g. prediction -> raw),
 * and avoids re-fetching during dashboard polling unless src/fallbackSrc/token changes.
 */
export default function AuthenticatedImage({
  src,
  fallbackSrc = null,
  token,
  alt = 'Protected capture image',
  style = {},
  className = '',
  onClick = null,
  onAuthError = null,
}) {
  const [objectUrl, setObjectUrl] = useState(null);
  const [loading, setLoading] = useState(Boolean(src || fallbackSrc));
  const [errorMsg, setErrorMsg] = useState('');
  const [usedFallback, setUsedFallback] = useState(false);

  useEffect(() => {
    if (!token || (!src && !fallbackSrc)) {
      setObjectUrl(null);
      setLoading(false);
      setErrorMsg(!token ? 'Authentication required to view image.' : 'No image URL available.');
      return;
    }

    const controller = new AbortController();
    let createdUrl = null;
    let cancelled = false;

    const fetchWithAuth = async (url) => {
      const res = await fetch(url, {
        headers: { Authorization: `Bearer ${token}` },
        signal: controller.signal,
      });
      if (res.status === 401 || res.status === 403) {
        const authErr = new Error('Session expired or unauthorized.');
        authErr.isAuth = true;
        throw authErr;
      }
      if (!res.ok) {
        throw new Error(`Image unavailable (${res.status})`);
      }
      const blob = await res.blob();
      return URL.createObjectURL(blob);
    };

    const load = async () => {
      setLoading(true);
      setErrorMsg('');
      setUsedFallback(false);

      try {
        if (src) {
          try {
            createdUrl = await fetchWithAuth(src);
            if (!cancelled) {
              setObjectUrl(createdUrl);
              setLoading(false);
            }
            return;
          } catch (primaryErr) {
            if (primaryErr.name === 'AbortError' || primaryErr.isAuth) {
              throw primaryErr;
            }
            if (fallbackSrc && fallbackSrc !== src) {
              createdUrl = await fetchWithAuth(fallbackSrc);
              if (!cancelled) {
                setUsedFallback(true);
                setObjectUrl(createdUrl);
                setLoading(false);
              }
              return;
            }
            throw primaryErr;
          }
        } else if (fallbackSrc) {
          createdUrl = await fetchWithAuth(fallbackSrc);
          if (!cancelled) {
            setObjectUrl(createdUrl);
            setLoading(false);
          }
        }
      } catch (err) {
        if (err.name === 'AbortError' || cancelled) return;
        if (err.isAuth) {
          onAuthError?.();
        }
        setObjectUrl(null);
        setErrorMsg(err.message || 'Failed to load image.');
        setLoading(false);
      }
    };

    load();

    return () => {
      cancelled = true;
      controller.abort();
      if (createdUrl) {
        URL.revokeObjectURL(createdUrl);
      }
    };
  }, [src, fallbackSrc, token, onAuthError]);

  if (loading) {
    return (
      <div
        style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: '0.45rem',
          color: '#cbd5e1',
          padding: '1.5rem',
          fontSize: '0.8rem',
          ...style,
        }}
      >
        <RefreshCw size={20} className="spin" />
        <span>Loading protected image...</span>
      </div>
    );
  }

  if (errorMsg || !objectUrl) {
    return (
      <div
        style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: '0.45rem',
          color: '#cbd5e1',
          padding: '1.5rem',
          textAlign: 'center',
          fontSize: '0.8rem',
          ...style,
        }}
      >
        <ImageOff size={24} />
        <span>{errorMsg || 'Image unavailable'}</span>
      </div>
    );
  }

  return (
    <div style={{ position: 'relative', width: '100%', height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
      <img
        src={objectUrl}
        alt={alt}
        className={className}
        style={style}
        onClick={onClick || undefined}
      />
      {usedFallback && (
        <div
          style={{
            position: 'absolute',
            bottom: '8px',
            left: '8px',
            right: '8px',
            backgroundColor: 'rgba(180, 83, 9, 0.9)',
            color: '#fff',
            fontSize: '0.72rem',
            fontWeight: 600,
            padding: '0.3rem 0.55rem',
            borderRadius: '6px',
            display: 'flex',
            alignItems: 'center',
            gap: '0.35rem',
          }}
        >
          <AlertTriangle size={13} />
          <span>Annotated prediction unavailable; showing raw camera image.</span>
        </div>
      )}
    </div>
  );
}
