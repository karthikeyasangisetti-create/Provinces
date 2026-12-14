/* eslint-disable @typescript-eslint/no-explicit-any */
/* eslint-disable react-hooks/set-state-in-effect */
"use client";

import React, { useEffect, useMemo, useState } from 'react';
import DeckGL from '@deck.gl/react';
import { OrthographicView, LinearInterpolator } from '@deck.gl/core';
import { ScatterplotLayer, LineLayer, PathLayer, TextLayer } from '@deck.gl/layers';

export interface Node {
  id: number;
  x: number;
  y: number;
  type: number; // IDE
  name: string;
  base_kv: number;
  island_id?: number;
  mw?: number;
  mvar?: number;
  voltage_pu?: number;
}

export interface Edge {
  source: number;
  target: number;
  status: number;
  island_id?: number;
}

interface GridMapProps {
  nodes: Node[];
  edges: Edge[];
  onNodeSelect: (node: Node | null) => void;
  onNodeDrag?: (node: Node) => void;
  searchedNode: Node | null;
  layerToggles: {
    branches: boolean;
    labels: boolean;
    generators: boolean;
  };
  nodeSizeMultiplier: number;
  edgeWidthMultiplier: number;
}

export default function GridMap({ nodes, edges, onNodeSelect, onNodeDrag, searchedNode, layerToggles, nodeSizeMultiplier, edgeWidthMultiplier }: GridMapProps) {
  const [viewState, setViewState] = useState({
    target: [0, 0, 0] as [number, number, number],
    zoom: -2,
    minZoom: -15,
    maxZoom: 10,
    transitionDuration: 0,
    transitionInterpolator: undefined as any,
  });

  // Pan to searched node
  useEffect(() => {
    if (searchedNode) {
      // eslint-disable-next-line react-hooks/exhaustive-deps
      setViewState((v) => ({
        ...v,
        target: [searchedNode.x, searchedNode.y, 0] as [number, number, number],
        zoom: 2, // zoom in
        transitionDuration: 1000,
        transitionInterpolator: new LinearInterpolator({ transitionProps: ['target', 'zoom'] }),
      }));
    }
  }, [searchedNode]);

  // Precompute O(1) dictionary
  const nodeDict = useMemo(() => {
    const dict: Record<number, Node> = {};
    for (const node of nodes) {
      dict[node.id] = node;
    }
    return dict;
  }, [nodes]);

  // Heatmap Color scale (0.85 to 1.15 pu)
  const getHeatmapColor = (pu: number): [number, number, number] => {
    if (pu < 0.95) return [255, 0, 0];    // Red (Undervoltage)
    if (pu > 1.05) return [255, 165, 0];  // Orange (Overvoltage)
    return [0, 255, 0];                   // Green (Normal)
  };

  // PSS/E Base kV Color Standard
  const getBaseKvColor = (kv: number): [number, number, number] => {
    if (kv >= 345) return [220, 38, 38];     // Red
    if (kv >= 230) return [234, 88, 12];     // Orange
    if (kv >= 138) return [37, 99, 235];     // Blue
    if (kv >= 69) return [30, 41, 59];       // Black/Dark Gray
    return [148, 163, 184];                  // Light Gray (Default)
  };

  const getLineWidth = (kv: number): number => {
    if (kv >= 345) return 8;
    if (kv >= 230) return 6;
    if (kv >= 138) return 4;
    return 2;
  };

  // Derived datasets
  const busbars = useMemo(() => nodes.filter((n) => n.type === 1 || n.type === 3), [nodes]);
  const generators = useMemo(() => nodes.filter((n) => n.type === 2), [nodes]);

  // Drag handlers
  const handleDragStart = (info: any) => {
    if (info.object) {
      onNodeSelect(info.object as Node);
      return true; // prevent viewport pan
    }
    return false;
  };

  const handleDrag = (info: any) => {
    if (info.object && info.coordinate && onNodeDrag) {
      const draggedNode = { ...info.object, x: info.coordinate[0], y: info.coordinate[1] };
      onNodeDrag(draggedNode);
    }
  };

  const layers = [
    layerToggles.branches && new LineLayer({
      id: 'edges-layer',
      data: edges,
      getSourcePosition: (d) => {
        const src = nodeDict[d.source];
        return src ? [src.x, src.y] : [0, 0];
      },
      getTargetPosition: (d) => {
        const tgt = nodeDict[d.target];
        return tgt ? [tgt.x, tgt.y] : [0, 0];
      },
      getColor: (d) => {
        const src = nodeDict[d.source];
        return src ? getBaseKvColor(src.base_kv) : [100, 100, 100];
      },
      getWidth: 1 * edgeWidthMultiplier,
      widthUnits: 'pixels',
      widthMinPixels: 1 * edgeWidthMultiplier,
      widthMaxPixels: 3 * edgeWidthMultiplier,
      pickable: false,
      updateTriggers: {
        getSourcePosition: [nodeDict],
        getTargetPosition: [nodeDict]
      }
    }),
    
    // Busbars (thick lines dynamically scaling)
    new PathLayer({
      id: 'busbars-layer',
      data: busbars,
      getPath: (d) => [[d.x - 2, d.y], [d.x + 2, d.y]], // Shrunk for 1000px grid
      getColor: (d) => d.voltage_pu ? getHeatmapColor(d.voltage_pu) : getBaseKvColor(d.base_kv),
      getWidth: 4 * nodeSizeMultiplier,
      widthUnits: 'pixels',
      widthMinPixels: 3 * nodeSizeMultiplier,
      widthMaxPixels: 8 * nodeSizeMultiplier,
      capRounded: false,
      pickable: true,
      autoHighlight: true,
      onClick: (info) => {
        if (info.object) onNodeSelect(info.object as Node);
      },
      onDragStart: handleDragStart,
      onDrag: handleDrag,
    }),

    // Generators (Magenta circles dynamically scaling)
    layerToggles.generators && new ScatterplotLayer({
      id: 'generators-layer',
      data: generators,
      getPosition: (d) => [d.x, d.y],
      getFillColor: (d) => d.voltage_pu ? getHeatmapColor(d.voltage_pu) : [217, 70, 239], // Fuchsia/Magenta or Heatmap
      getLineColor: [255, 255, 255],
      stroked: true,
      getLineWidth: 2 * nodeSizeMultiplier,
      lineWidthUnits: 'pixels',
      lineWidthMinPixels: 1 * nodeSizeMultiplier,
      getRadius: 6 * nodeSizeMultiplier,
      radiusUnits: 'pixels',
      radiusMinPixels: 4 * nodeSizeMultiplier,
      radiusMaxPixels: 12 * nodeSizeMultiplier,
      pickable: true,
      autoHighlight: true,
      onClick: (info) => {
        if (info.object) onNodeSelect(info.object as Node);
      },
      onDragStart: handleDragStart,
      onDrag: handleDrag,
    }),

    // Labels (LOD Optimized)
    layerToggles.labels && viewState.zoom > -2 && new TextLayer({
      id: 'labels-layer',
      data: nodes,
      getPosition: (d) => [d.x, d.y - 4], // Reduced offset for pixel scale
      getText: (d) => {
        let txt = `${d.id} | ${d.base_kv}kV`;
        if (d.voltage_pu) txt += ` | ${d.voltage_pu.toFixed(2)}pu`;
        if (d.mw !== undefined) txt += ` | ${d.mw.toFixed(0)}MW`;
        return txt;
      },
      getSize: 12,
      sizeUnits: 'pixels',
      sizeMinPixels: 10,
      sizeMaxPixels: 16,
      getColor: [100, 116, 139], // slate-500, visible in light/dark mode
      getAlignmentBaseline: 'bottom',
      getTextAnchor: 'middle',
      pickable: false,
    }),
  ].filter(Boolean);

  const zoomIn = () => setViewState((v) => ({ ...v, zoom: v.zoom + 1, transitionDuration: 300, transitionInterpolator: new LinearInterpolator({ transitionProps: ['target', 'zoom'] }) as any }));
  const zoomOut = () => setViewState((v) => ({ ...v, zoom: v.zoom - 1, transitionDuration: 300, transitionInterpolator: new LinearInterpolator({ transitionProps: ['target', 'zoom'] }) as any }));
  const fitBounds = () => setViewState((v) => ({ ...v, target: [0, 0, 0] as [number, number, number], zoom: -2, transitionDuration: 500, transitionInterpolator: new LinearInterpolator({ transitionProps: ['target', 'zoom'] }) as any }));

  return (
    <div className="relative w-full h-full bg-slate-50 dark:bg-slate-900 overflow-hidden transition-colors duration-200">
      <DeckGL
        views={new OrthographicView()}
        viewState={viewState}
        onViewStateChange={({ viewState }) => setViewState(viewState as any)}
        controller={true}
        layers={layers as any}
        getTooltip={({ object }) => object && `${(object as Node).name || 'Bus'} (ID: ${(object as Node).id})`}
      />
      
      {/* Floating Toolbar */}
      <div className="absolute bottom-6 right-6 flex flex-col bg-white dark:bg-slate-800 border border-gray-300 dark:border-slate-700 shadow-md rounded-md overflow-hidden z-10 text-gray-700 dark:text-gray-300 transition-colors duration-200">
        <button onClick={zoomIn} className="p-2 hover:bg-gray-100 dark:hover:bg-slate-700 border-b border-gray-200 dark:border-slate-700" title="Zoom In">
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" /></svg>
        </button>
        <button onClick={zoomOut} className="p-2 hover:bg-gray-100 dark:hover:bg-slate-700 border-b border-gray-200 dark:border-slate-700" title="Zoom Out">
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M20 12H4" /></svg>
        </button>
        <button onClick={fitBounds} className="p-2 hover:bg-gray-100 dark:hover:bg-slate-700" title="Fit to Screen">
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4" /></svg>
        </button>
      </div>

      {/* Floating Legend Overlay */}
      <div className="absolute bottom-6 left-6 p-4 bg-white/90 dark:bg-slate-800/90 backdrop-blur border border-gray-300 dark:border-slate-700 shadow-lg rounded-lg z-10 text-xs text-gray-800 dark:text-gray-200 transition-colors duration-200">
        <h3 className="font-bold mb-3 border-b border-gray-300 dark:border-slate-600 pb-1">PSS/E Legend</h3>
        
        <div className="grid grid-cols-2 gap-x-6 gap-y-3">
          <div>
            <p className="font-semibold mb-1 text-gray-500 dark:text-gray-400">Node Types</p>
            <div className="flex items-center gap-2 mb-1">
              <div className="w-4 h-1 bg-red-600"></div> <span>Slack Bus</span>
            </div>
            <div className="flex items-center gap-2 mb-1">
              <div className="w-3 h-3 rounded-full bg-fuchsia-500 border border-white"></div> <span>Generator</span>
            </div>
            <div className="flex items-center gap-2">
              <div className="w-4 h-1 bg-slate-800 dark:bg-slate-400"></div> <span>Load Bus</span>
            </div>
          </div>
          
          <div>
            <p className="font-semibold mb-1 text-gray-500 dark:text-gray-400">Base kV Colors</p>
            <div className="flex items-center gap-2 mb-1">
              <div className="w-4 h-1 bg-red-600"></div> <span>&ge; 345 kV</span>
            </div>
            <div className="flex items-center gap-2 mb-1">
              <div className="w-4 h-1 bg-orange-600"></div> <span>230 kV</span>
            </div>
            <div className="flex items-center gap-2 mb-1">
              <div className="w-4 h-1 bg-blue-600"></div> <span>138 kV</span>
            </div>
            <div className="flex items-center gap-2">
              <div className="w-4 h-1 bg-slate-800 dark:bg-slate-400"></div> <span>&lt; 138 kV</span>
            </div>
          </div>
        </div>
      </div>

    </div>
  );
}
