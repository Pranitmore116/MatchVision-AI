import { useState, useEffect } from 'react';

/**
 * Resolves cross-origin http:// loopback media URLs into same-origin Blob URLs
 * when hosted over HTTPS (e.g. GitHub Pages -> http://127.0.0.1:8000), bypassing
 * browser mixed-content / automatic-HTTPS upgrades on <video> and poster tags.
 */
export function useSafeMediaUrl(url?: string): {
  mediaUrl: string | undefined;
  isFetchingMedia: boolean;
  fetchFailed: boolean;
} {
  const needsBlobBridge =
    Boolean(url) &&
    typeof window !== 'undefined' &&
    window.location.protocol === 'https:' &&
    Boolean(url?.startsWith('http://'));

  const [blobUrl, setBlobUrl] = useState<string | undefined>(undefined);
  const [isFetchingMedia, setIsFetchingMedia] = useState<boolean>(needsBlobBridge);
  const [fetchFailed, setFetchFailed] = useState<boolean>(false);

  useEffect(() => {
    if (!url || !needsBlobBridge) {
      setBlobUrl(undefined);
      setIsFetchingMedia(false);
      setFetchFailed(false);
      return;
    }

    let cancelled = false;
    let createdUrl: string | undefined;
    const controller = new AbortController();
    setIsFetchingMedia(true);
    setFetchFailed(false);

    fetch(url, { signal: controller.signal, mode: 'cors' })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.blob();
      })
      .then((blob) => {
        if (cancelled) return;
        createdUrl = URL.createObjectURL(blob);
        setBlobUrl(createdUrl);
        setIsFetchingMedia(false);
      })
      .catch((err) => {
        if (cancelled || err?.name === 'AbortError') return;
        setFetchFailed(true);
        setIsFetchingMedia(false);
      });

    return () => {
      cancelled = true;
      controller.abort();
      if (createdUrl) {
        URL.revokeObjectURL(createdUrl);
      }
    };
  }, [url, needsBlobBridge]);

  return {
    mediaUrl: needsBlobBridge ? blobUrl : url,
    isFetchingMedia,
    fetchFailed,
  };
}
