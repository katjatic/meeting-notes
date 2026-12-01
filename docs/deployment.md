# Deployment

Move to the next stage only when the project needs it. Do not add later-stage tooling early.

## Stage 1: Manual
- Run the backend with `uvicorn` and build the frontend with `npm run build`.
- Keep the exact commands and server steps in this file as they change.

## Stage 2: Docker Compose
- `backend/Dockerfile` and `frontend/Dockerfile`, started together by `docker-compose.yml` in the project root.
- Store the SQLite file in a Docker volume so it survives container restarts.
- Pass `.env` at runtime. Never copy it into an image.
- Use this stage when the app must run the same way on more than one machine.

## Stage 3: Terraform
- Infrastructure code lives in `infra/`.
- Never commit `terraform.tfstate` or secrets.
- Always run `terraform plan` and review it before `terraform apply`.
- Use this stage only when cloud resources must be created and managed repeatably.

## Rules
- Update this file with every deployment change.
- Ask for approval before moving to the next stage.