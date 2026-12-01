FROM node:22-alpine
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
COPY design-system/ /app/design-system/
EXPOSE 5173
CMD ["npm", "run", "dev:api", "--", "--host", "0.0.0.0"]
