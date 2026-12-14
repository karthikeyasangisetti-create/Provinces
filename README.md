# Provinces – Power Grid Visualization

## About the Project

Provinces is a web application that helps visualize the structure of an electrical power grid.

Power grids can contain hundreds or even thousands of buses (nodes) connected through transmission lines. Understanding how all these connections are arranged can be difficult when looking at raw data alone.

This project takes a PSS/E RAW file and turns its network information into a visual graph. This makes it easier to see how buses are connected and understand the overall structure of the grid.

## What Can It Do?

Some of the main features of the project are:

- **Upload a grid file:** Upload a PSS/E RAW file to load the power-grid data.
- **Visualize the network:** View buses as nodes and transmission lines as connections between them.
- **View grid islands:** Identify separate connected parts of the network.
- **Change the layout:** Arrange the graph using different layout algorithms.
- **Explore the graph:** Zoom in, move around and interact with the network visualization.
- **View grid information:** Inspect details such as bus names and voltage levels.

## Technologies Used

**Frontend**
- Next.js
- React
- TypeScript
- Deck.gl

**Backend**
- Python
- Flask
- Python-igraph

## Project Structure

```text
Provinces/
│
├── backend/
│   ├── app.py
│   ├── requirements.txt
│   └── grid_viz/
│       ├── engine/
│       ├── layout/
│       └── parser/
│
├── frontend/
│   ├── src/
│   ├── public/
│   └── package.json
│
├── Islands.py
├── build_graph.py
├── extract_edges.py
└── README.md
```

## Running the Project Locally

You need Python and Node.js installed on your system.

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd Provinces
```

### 2. Start the backend

Open a terminal in the project folder:

```bash
cd backend
python -m venv venv
```

Install the required Python packages:

```bash
# Windows
venv\Scripts\python.exe -m pip install -r requirements.txt

# macOS / Linux
source venv/bin/activate
pip install -r requirements.txt
```

Start the Flask server:

```bash
python app.py
```

The backend should be available at:

```text
http://127.0.0.1:5000
```

### 3. Start the frontend

Open another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the application in your browser:

```text
http://localhost:3000
```

Keep both terminals running while using the application.

## What I Learned

While exploring and working with this project, I got the opportunity to understand:

- How a frontend communicates with a Python backend.
- How uploaded files can be processed using Flask.
- How graph data structures represent connected networks.
- How graph algorithms can identify connected components.
- How interactive visualizations can make complex data easier to understand.

## Future Improvements

There are a few areas where the project can be improved:

- Improve support for different sections and equipment in PSS/E RAW files.
- Add more detailed power-flow analysis.
- Improve the accuracy of voltage-related visualizations.
- Add more options to explore and filter grid information.
- Improve error handling for invalid or unsupported input files.

---

**Note:** This project is based on an existing codebase that I am exploring and working on. I plan to understand its implementation and make my own improvements as I continue developing it.
