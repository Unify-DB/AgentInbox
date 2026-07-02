/** @type {import('next').NextConfig} */
const nextConfig = {
  // Emit a self-contained server bundle so the Docker image can run
  // `node server.js` without the full node_modules tree.
  output: "standalone",
  // Disable gzip so the SSE proxy (/api/events) streams frames immediately
  // instead of buffering them inside the compressor. Fine for a local app.
  compress: false,
};

export default nextConfig;
