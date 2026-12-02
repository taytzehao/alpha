FROM node:24-slim

ENV NODE_ENV=production

WORKDIR /engine

COPY package.json package-lock.json ./
# Showdown's optional deps (databases, mail) serve its chat server, not the simulator.
RUN npm ci --omit=optional --ignore-scripts && npm cache clean --force

COPY src ./src

USER node
EXPOSE 3000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
    CMD node -e "fetch('http://localhost:3000/health').then(r => process.exit(r.ok ? 0 : 1), () => process.exit(1))"

CMD ["node", "src/server.js"]
