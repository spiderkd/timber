FROM node:22-bookworm
WORKDIR /app
RUN npm install -g pnpm@10.7.1
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY --chown=node:node . .
USER node
EXPOSE 3000
CMD ["bash", "./start.sh"]
