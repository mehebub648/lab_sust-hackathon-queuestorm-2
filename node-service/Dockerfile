FROM node:20-slim
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY . .
# Note: the runtime does NOT need ../spec — core/enums.js carries a hard-coded
# fallback copy of the enums, so the image is self-contained. spec/ + samples/
# are only used by the local test suite (run from the monorepo root, not the image).
ENV PORT=8000
EXPOSE 8000
CMD ["node", "src/server.js"]
