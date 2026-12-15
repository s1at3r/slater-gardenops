# Running GardenOps on Kubernetes

The manifests in `deploy/k8s/` use Kustomize (built into `kubectl`) and target Rancher Desktop's
k3s out of the box, but work on any cluster with a default StorageClass and an ingress controller.

## Rancher Desktop

1. In **Preferences → Kubernetes**, make sure Kubernetes is enabled. Traefik (the ingress
   controller) is on by default.
2. Build the images where k3s can see them.

   With the **dockerd (moby)** engine:

   ```bash
   docker build -t slater-gardenops-api:dev backend
   docker build -t slater-gardenops-web:dev frontend
   ```

   With the **containerd** engine, build into the `k8s.io` namespace:

   ```bash
   nerdctl -n k8s.io build -t slater-gardenops-api:dev backend
   nerdctl -n k8s.io build -t slater-gardenops-web:dev frontend
   ```

3. Set a database password, then deploy:

   ```bash
   # edit POSTGRES_PASSWORD in deploy/k8s/kustomization.yaml (letters and digits only,
   # since it's placed in a connection URL), then:
   kubectl apply -k deploy/k8s
   kubectl -n gardenops get pods -w
   ```

4. Open **http://gardenops.localhost**.

The MQTT broker is a `LoadBalancer` service, so sensors on your network can publish to your
Mac's IP address on port 1883.

## Using published images

Tagged releases publish multi-arch images (amd64 + arm64) to GitHub Container Registry. Point the
`images:` section of `kustomization.yaml` at them:

```yaml
images:
  - name: gardenops-api
    newName: ghcr.io/s1at3r/slater-gardenops-api
    newTag: "0.1.0"
  - name: gardenops-web
    newName: ghcr.io/s1at3r/slater-gardenops-web
    newTag: "0.1.0"
```

## Notes

- The API runs a single replica on purpose: the MQTT listener lives in the API process.
- Postgres data lives on a 2 GiB PersistentVolumeClaim. Back it up with
  `kubectl -n gardenops exec db-0 -- pg_dump -U gardenops gardenops > backup.sql`.
- `kubectl delete -k deploy/k8s` removes everything, **including the namespace and the database
  volume**. Take a backup first if you want to keep your data.
