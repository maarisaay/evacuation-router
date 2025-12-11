## Deployment using Docker
1.  **Build the Docker image:**
    ```bash
    docker build -t evacuation-router-image .
    ```
    
2.  **Run the container:**
    The service will be accessible on port 8000 of your host machine.
    ```bash
    docker run -d -p 8000:8000 --name evacuation-router-app evacuation-router-image
    ```
    
3.  **Access the API documentation:**
    Open your browser to `http://localhost:8000/docs`