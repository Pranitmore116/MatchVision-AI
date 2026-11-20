import { describe, it, expect } from 'vitest';
import React from 'react';
import { render, screen } from '@testing-library/react';
import { StatCard } from '../components/shared/StatCard';
import { StatusBadge } from '../components/shared/StatusBadge';
import { VideoMetadataCard } from '../components/video/VideoMetadataCard';
import { Film } from 'lucide-react';
import { Video } from '../types';

describe('Shared UI Components', () => {
  it('renders StatCard with title and numeric value', () => {
    render(<StatCard title="Total Videos" value={42} subtitle="Ingested footage" icon={Film} />);
    expect(screen.getByText('Total Videos')).toBeInTheDocument();
    expect(screen.getByText('42')).toBeInTheDocument();
    expect(screen.getByText('Ingested footage')).toBeInTheDocument();
  });

  it('renders StatusBadge with correct style classes', () => {
    const { rerender } = render(<StatusBadge status="completed" />);
    expect(screen.getByText('Completed')).toBeInTheDocument();

    rerender(<StatusBadge status="queued" />);
    expect(screen.getByText('Queued')).toBeInTheDocument();

    rerender(<StatusBadge status="failed" />);
    expect(screen.getByText('Failed')).toBeInTheDocument();
  });

  it('renders VideoMetadataCard with extracted stream specifications', () => {
    const mockVideo: Video = {
      id: 'test-uuid-1234',
      original_filename: 'liverpool_vs_city.mp4',
      stored_filename: 'stored_uuid.mp4',
      file_size: 104857600, // 100 MB
      duration: 5400, // 90 mins
      fps: 60,
      width: 1920,
      height: 1080,
      frame_count: 324000,
      codec: 'h264',
      mime_type: 'video/mp4',
      thumbnail_path: null,
      validation_status: 'valid',
      metadata_status: 'extracted',
      status: 'ready',
      upload_timestamp: new Date().toISOString(),
      updated_at: null,
    };

    render(<VideoMetadataCard video={mockVideo} />);
    expect(screen.getByText('1920 × 1080')).toBeInTheDocument();
    expect(screen.getByText('90m 00s')).toBeInTheDocument();
    expect(screen.getByText('60.0 fps')).toBeInTheDocument();
    expect(screen.getByText('100.0 MB')).toBeInTheDocument();
  });
});
