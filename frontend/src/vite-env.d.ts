/// <reference types="vite/client" />

declare module 'react-plotly.js' {
    import { Component } from 'react';
    import Plotly from 'plotly.js-dist-min';

    interface PlotParams {
        data: Plotly.Data[];
        layout?: Partial<Plotly.Layout>;
        config?: Partial<Plotly.Config>;
        style?: React.CSSProperties;
        className?: string;
        useResizeHandler?: boolean;
        onInitialized?: (figure: any, graphDiv: any) => void;
        onUpdate?: (figure: any, graphDiv: any) => void;
    }

    class Plot extends Component<PlotParams> { }
    export default Plot;
}
