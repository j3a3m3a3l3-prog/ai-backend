const backendUrl = "http://localhost:8000";

//item counter, recently added
let itemsVisible = false;

function toggleItems() {
    const container = document.getElementById("itemsContainer");
    itemsVisible = !itemsVisible;
    container.style.display = itemsVisible ? "block" : "none";
    
    if (itemsVisible) {
        loadItems();
    }
}

// Add item to backend
async function addItem() {
    const input = document.getElementById("itemInput");
    const name = input.value.trim();
    
    if (!name) return;
    
    try {
        const response = await fetch(`${backendUrl}/items?name=${encodeURIComponent(name)}`, {
            method: "POST"
        });
        
        if (response.ok) {
            input.value = "";
             }
    } catch (error) {
        console.error("Error:", error);
    }
}

// Get items from backend
async function loadItems() {
    try {
        const response = await fetch(`${backendUrl}/items`);
        const data = await response.json();
        
        const list = document.getElementById("itemsList");
        list.innerHTML = "";
        
        data.items.forEach(item => {
            const li = document.createElement("li");
            li.textContent = `${item.id}: ${item.name}`;
            list.appendChild(li);
        });
    } catch (error) {
        console.error("Error:", error);
    }
}
//added script code:
async function deleteItem(id) {
    try{
        const response=await fetch(`${backendUrl}/items/${id}`,{method:"DELETE"});
        if (response.ok) loadItems();
    } catch (error) {
        console.error("Error:",error);
    }
}
//updated loadItems function:
async function loadItems(){
    try{
        const response=await fetch(`${backendUrl}/items`);
        const data=await response.json();

        const list=document.getElementById("itemsList");
        list.innerHTML="";
        //update total count
        document.getElementById("totalCount").textContent=data.items.length;

        data.items.forEach(item=>{
            const li=document.createElement("li");
            li.innerHTML=`
            ${item.id}:${item.name}
            <button class="delete-btn" onclick="deleteItem(${item.id})">Delete</button>`;
            list.appendChild(li);
        });
    }catch(error){
        console.error("Error:",error);
    }
}

async function findSimilar(){
    const itemId=document.getElementById("similarToId").value;
    if (!itemId) return;
    try{
        const response=await fetch(`${backendUrl}/similar/${itemId}`);
        const data=await response.json();

        const resultDiv=document.getElementById("similarResults");
        resultDiv.innerHTML="<4>Similar Items: </h4>";
        
        data.results.forEach(item=>{
            resultDiv.innerHTML+=`
            <div>${item.name}(similarity:${item.similarity})</div`;
        });
    }catch (error) {
        console.error("Error:",error);
    }
}



